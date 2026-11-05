"""隔离模型环境的常驻 JSON worker"""
from __future__ import annotations

import contextlib
import json
import os
import resource
import sys
import time
from pathlib import Path

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[key] = "4"
os.environ["HF_HUB_OFFLINE"] = "1"
# VAD 要 0.8 秒静音才断句，再留一点余量；边录边转时，离文件末尾不到这么久的段可能还没说完
TAIL = 1.2
# 一口气说超过 LONG 秒不停时，在 SEARCH–LONG 秒之间最安静的 0.2 秒处切开，不从词中间切
SEARCH, LONG = 15, 25


def split(samples, begin, end, rate):
    import numpy as np
    cuts, frame = [begin], rate // 100
    while end - cuts[-1] > LONG * rate:
        low = cuts[-1] + SEARCH * rate
        part = samples[low:cuts[-1] + LONG * rate]
        energy = (part[:len(part) // frame * frame].reshape(-1, frame) ** 2).mean(axis=1)
        quiet = int(np.convolve(energy, np.ones(20), "valid").argmin())
        cuts.append(low + (quiet + 10) * frame)
    return list(zip(cuts, cuts[1:] + [end]))


class Worker:
    def __init__(self, name, local_only=False):
        self.name = name
        self.local_only = local_only
        self.model = None
        self.vad = None
        self.torch_ready = False
        self.bias = None

    def init_torch(self):
        if not self.torch_ready:
            import torch
            torch.set_num_threads(4)
            torch.set_num_interop_threads(1)
            self.torch_ready = True

    def prepare(self, audio, start=0, final=True):
        """在停顿处切段。边录边转时（final 为假）只从 start 秒往后看，只交出后面已经有 TAIL 秒静音的段，
        done_until 是下次该从哪里接着看"""
        import soundfile as sf
        started = time.perf_counter()
        if self.vad is None:
            self.init_torch()
            from funasr import AutoModel
            path = Path.home() / ".cache/modelscope/hub/models/iic/speech_fsmn_vad_zh-cn-16k-common-pytorch"
            if self.local_only:
                for filename in ("model.pt", "config.yaml", "configuration.json", "am.mvn"):
                    if not (path / filename).is_file():
                        raise FileNotFoundError(f"缺少 VAD 文件：{path / filename}")
            self.vad = AutoModel(model=str(path), device="cpu", ncpu=4, disable_update=True,
                                 disable_pbar=True, disable_log=True, max_single_segment_time=3600000)
        loaded = time.perf_counter() - started
        samples, rate = sf.read(audio, dtype="float32")
        assert rate == 16000 and samples.ndim == 1
        first, tail = round(start * rate), round(TAIL * rate)
        if first > len(samples):
            raise ValueError(f"--from {start} 超出音频长度 {len(samples) / rate:.2f} 秒")
        started = time.perf_counter()
        result = self.vad.generate(input=samples[first:], cache={}, disable_pbar=True) if len(samples) > first else []
        bounds = []
        done = len(samples) if final else max(first, len(samples) - tail)
        for begin, end in (result[0]["value"] if result else []):
            pieces = split(samples, first + int(begin * 16), first + int(end * 16), rate)
            closed = final or len(samples) - pieces[-1][1] >= tail
            rest = pieces[-1][0]
            if not closed:
                # 最后一截离末尾太近，可能还在说，留到下次；前面已经切开的先交出去
                pieces = pieces[:-1]
            for k, (begin, end) in enumerate(pieces):
                # 只在停顿处往外留 0.2 秒；切在一口气中间的地方本来就是最安静的点，不用留
                if k == 0:
                    begin = max(first, begin - 3200)
                if closed and k == len(pieces) - 1:
                    end = min(len(samples), end + 3200)
                if bounds and begin < bounds[-1][1]:
                    begin = bounds[-1][1]
                if end > begin:
                    # Keep every model below its tested per-call window
                    bounds.extend([[i, min(i + 480000, end)] for i in range(begin, end, 480000)])
            if not closed:
                done = max(first, rest - 3200 if not pieces else rest, bounds[-1][1] if bounds else 0)
                break
            if bounds:
                done = max(done, bounds[-1][1])
        return dict(bounds=bounds, duration=len(samples) / rate, done_until=done / rate,
                    vad_seconds=time.perf_counter() - started, load_seconds=loaded)

    def recognize(self, audio, bounds, hotwords=None, system_prompt=None, hotword_mode="prompt"):
        """hotword_mode 为 bias 时，Qwen 的热词走解码时加分（stt 用），否则拼进提示词（对比页用）"""
        hotwords = list(hotwords or []) if self.name in ("qwen", "nano") else []
        bias_words = hotwords if self.name == "qwen" and hotword_mode == "bias" else []
        if bias_words:
            hotwords = []
        import soundfile as sf
        if not bounds:
            return dict(text="", seconds=0, load_seconds=0, segments=[], skipped=True, applied_hotwords=[])
        started = time.perf_counter()
        if self.model is None:
            if self.name == "qwen":
                from mlx_audio.stt import load
                path = Path.home() / ".cache/huggingface/hub/models--mlx-community--Qwen3-ASR-0.6B-8bit/snapshots/89e96d92ba34aca20b3e29fb10cc284097d1219f"
                if self.local_only:
                    for filename in ("model.safetensors", "config.json", "vocab.json", "merges.txt", "preprocessor_config.json", "tokenizer_config.json"):
                        if not (path / filename).is_file():
                            raise FileNotFoundError(f"缺少 Qwen 文件：{path / filename}")
                self.model = load(str(path))
            elif self.name == "nano":
                self.init_torch()
                from ai_voice.stt.engines.funasr_models import load_model
                self.model = load_model("fun-asr-nano-2512", local_only=self.local_only)
            else:
                from ai_voice.stt.engines.sherpa_onnx import load_model
                self.model = load_model(local_only=self.local_only)
            loaded = time.perf_counter() - started
        else:
            loaded = 0
        samples, rate = sf.read(audio, dtype="float32")
        segments = []
        prompt_args = {}
        if system_prompt and self.name == 'qwen':
            import inspect
            if 'system_prompt' in inspect.signature(self.model.generate).parameters:
                prompt_args['system_prompt'] = system_prompt
        bias = self.bias_for(bias_words) if bias_words else None
        written, fallback = [], []
        started = time.perf_counter()
        for index, (begin, end) in enumerate(bounds):
            chunk = samples[begin:end]
            if self.name == "qwen":
                import mlx.core as mx
                text = None
                if bias:
                    from .bias import installed, runaway
                    bias.reset()
                    seconds = (end - begin) / rate
                    with installed(bias):
                        text = self.model.generate(chunk, max_tokens=min(512, int(seconds * 15) + 40), temperature=0,
                                                   repetition_penalty=1.0, **prompt_args).text
                    if runaway(text, seconds):
                        fallback.append(index)
                        text = None
                    else:
                        written += [dict(w, segment=index) for w in bias.words()]
                if text is None:
                    text = self.model.generate(chunk, max_tokens=512, temperature=0, hotwords=hotwords, **prompt_args).text
                mx.synchronize()
            elif self.name == "nano":
                import torch
                result = self.model.generate(input=torch.from_numpy(chunk), cache={}, batch_size=1,
                    disable_pbar=True, output_timestamp=False, itn=True, hotwords=hotwords, llm_dtype="fp32",
                    max_length=512, llm_kwargs={"do_sample": False})
                text = result[0].get("text", "") if result else ""
            else:
                stream = self.model.create_stream()
                stream.accept_waveform(rate, chunk)
                self.model.decode_stream(stream)
                text = stream.result.text
            segments.append(dict(start=begin / rate, end=end / rate, text=text.strip()))
        result = dict(text="\n".join(x["text"] for x in segments), segments=segments, applied_hotwords=hotwords,
                      prompt_used=bool(prompt_args),
                      seconds=time.perf_counter() - started, load_seconds=loaded,
                      process_peak_gib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**3)
        if self.name == "qwen":
            result["mlx_peak_gib"] = mx.get_peak_memory() / 1024**3
        if bias_words:
            result.update(applied_hotwords=[], hotwords=dict(count=len(bias_words), written=written, fallback_segments=fallback))
        return result

    def bias_for(self, words):
        """前缀树按词表缓存，同一份词表连着用不重建"""
        key = tuple(words)
        if self.bias is None or self.bias[0] != key:
            from .bias import Bias
            self.bias = (key, Bias(self.model._tokenizer, words))
        return self.bias[1]


def main():
    worker = Worker(sys.argv[1])
    for line in sys.stdin:
        try:
            request = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                result = (worker.prepare(request["audio"]) if request["action"] == "prepare" else
                          worker.recognize(request["audio"], request["bounds"], request.get("hotwords")))
            response = dict(ok=True, result=result)
        except Exception as error:
            import traceback
            traceback.print_exc(file=sys.stderr)
            response = dict(ok=False, error=str(error))
        print(json.dumps(response, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
