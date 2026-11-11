"""FSMN-VAD 的 onnx 推理，不需要 torch

e2e_vad.py 原样拷自 funasr-onnx 0.4.10（MIT，见 LICENSE-FunASR，https://github.com/modelscope/FunASR）；
特征前端和推理循环改写自同一个包的 vad_bin.py、utils/frontend.py。

和 funasr 1.4 的 PyTorch 版的差别：那边默认开「动态静音阈值」，说话累计越久，停顿多短都切，
长音频后半段会被切成碎段、段边缘丢字；这里用固定阈值。固定 0.8 秒时两边 112 条里 101 条切法相同"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .e2e_vad import E2EVadModel

MODEL = Path.home() / ".cache/modelscope/hub/models/iic/speech_fsmn_vad_zh-cn-16k-common-onnx"
FILES = ["model_quant.onnx", "config.yaml", "am.mvn"]
# 停顿多久算一句结束。1.5 秒时短句的切法和原来一样，7 分钟拼接从 71 段降到 22 段，固定集错误数不变
SILENCE_MS = 1500


def load_cmvn(path):
    """am.mvn 里 <AddShift> 和 <Rescale> 下一行的数字"""
    lines = [line.split() for line in Path(path).read_text(encoding="utf-8").splitlines() if line.split()]
    rows = {}
    for item, following in zip(lines, lines[1:]):
        if item[0] in ("<AddShift>", "<Rescale>") and following[0] == "<LearnRateCoef>":
            rows[item[0]] = following[3:-1]
    if len(rows) != 2:
        raise ValueError(f"am.mvn 里没有 <AddShift> / <Rescale>：{path}")
    return np.array([rows["<AddShift>"], rows["<Rescale>"]], dtype=np.float64)


class FsmnVad:
    def __init__(self, folder=MODEL, silence_ms=SILENCE_MS, longest_ms=3600000, threads=4):
        import kaldi_native_fbank as knf
        import onnxruntime as ort
        import yaml
        folder = Path(folder)
        config = yaml.safe_load((folder / "config.yaml").read_text())
        front = config["frontend_conf"]
        opts = knf.FbankOptions()
        opts.frame_opts.samp_freq = front["fs"]
        opts.frame_opts.dither = front["dither"]
        opts.frame_opts.window_type = front["window"]
        opts.frame_opts.frame_shift_ms = float(front["frame_shift"])
        opts.frame_opts.frame_length_ms = float(front["frame_length"])
        opts.mel_opts.num_bins = front["n_mels"]
        opts.energy_floor = 0
        opts.frame_opts.snip_edges = True
        opts.mel_opts.debug_mel = False
        self.knf, self.opts = knf, opts
        self.lfr_m, self.lfr_n = front["lfr_m"], front["lfr_n"]
        self.cmvn = load_cmvn(folder / "am.mvn")
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.log_severity_level = 4
        options.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(str(folder / "model_quant.onnx"), sess_options=options,
                                            providers=["CPUExecutionProvider"])
        self.inputs = [x.name for x in self.session.get_inputs()]
        self.outputs = [x.name for x in self.session.get_outputs()]
        self.scorer = dict(config["model_conf"], max_single_segment_time=longest_ms)
        self.silence_ms = silence_ms
        self.encoder = config["encoder_conf"]

    def features(self, samples):
        fbank = self.knf.OnlineFbank(self.opts)
        fbank.accept_waveform(self.opts.frame_opts.samp_freq, (samples * (1 << 15)).tolist())
        frames = np.array([fbank.get_frame(i) for i in range(fbank.num_frames_ready)], dtype=np.float32)
        if not len(frames):
            return frames
        # LFR：每帧拼上前后共 lfr_m 帧，不够的用首尾帧补
        pad = (self.lfr_m - 1) // 2
        frames = np.vstack([np.tile(frames[0], (pad, 1)), frames])
        count = int(np.ceil((len(frames) - pad) / self.lfr_n))
        stacked = []
        for i in range(count):
            window = frames[i * self.lfr_n:i * self.lfr_n + self.lfr_m]
            if len(window) < self.lfr_m:
                window = np.vstack([window, np.tile(frames[-1], (self.lfr_m - len(window), 1))])
            stacked.append(window.reshape(-1))
        stacked = np.array(stacked, dtype=np.float32)
        return ((stacked + self.cmvn[0:1, :stacked.shape[1]]) * self.cmvn[1:2, :stacked.shape[1]]).astype(np.float32)

    def __call__(self, samples):
        """16k 单声道 float32，返回 [[开始毫秒, 结束毫秒], ...]"""
        feats = self.features(np.asarray(samples, dtype=np.float32))
        total = len(feats)
        if not total:
            return []
        scorer = E2EVadModel(self.scorer)
        layers, dim, order = self.encoder["fsmn_layers"], self.encoder["proj_dim"], self.encoder["lorder"]
        cache = [np.zeros((1, dim, order - 1, 1), dtype=np.float32) for _ in range(layers)]
        waveform = np.asarray(samples, dtype=np.float32)[None, :]
        segments, offset, step = [], 0, min(total, 6000)
        while offset < total:
            final = offset + step >= total - 1
            length = total - offset if final else step
            package = feats[None, offset:offset + length, :]
            audio = waveform[:, offset * 160:min(waveform.shape[-1], (offset + length - 1) * 160 + 400)]
            try:
                scores, *cache = self.session.run(self.outputs, dict(zip(self.inputs, [package, *cache])))
            except Exception:
                return []  # onnxruntime 跑不动的输入按没有人声处理，和 funasr-onnx 一样
            part = scorer(scores, audio, is_final=final, max_end_sil=self.silence_ms, online=False)
            if part:
                segments += part[0]
            if final:
                break
            offset += length
        return segments

    def generate(self, input, **_):
        """和 funasr AutoModel 一样的返回格式，Worker 和测试都按这个用"""
        return [dict(value=self(input))]
