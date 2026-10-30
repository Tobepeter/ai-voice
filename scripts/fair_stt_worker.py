"""单配置独立进程：全量质量轮 + 固定 20 条性能样本重复三轮"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import platform
import resource
import signal
import time
from importlib.metadata import version
from pathlib import Path

for name in ["OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"]:
    os.environ[name] = "4"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import numpy as np
import soundfile as sf


def local_model(repo):
    root = Path.home() / ".cache/huggingface/hub" / ("models--" + repo.replace("/", "--"))
    paths = sorted((root / "snapshots").iterdir())
    assert len(paths) == 1, f"Select an explicit revision: {paths}"
    return paths[0]


class Engine:
    def __init__(self, engine, model, device):
        self.engine, self.name = engine, model
        self.identity = dict(engine=engine, model=model, device=device, threads=4)
        if engine == "faster-whisper":
            from faster_whisper import WhisperModel
            repo = "mobiuslabsgmbh/faster-whisper-large-v3-turbo" if model == "turbo" else "Systran/faster-whisper-" + model
            path = local_model(repo)
            self.model = WhisperModel(str(path), device="cpu", compute_type="int8", cpu_threads=4, num_workers=1,
                                      local_files_only=True)
            self.identity.update(path=str(path), dtype="int8", version=version("faster-whisper"))
        elif engine == "whisper-cpp":
            path = local_model("ggerganov/whisper.cpp") / ("ggml-" + model + ".bin")
            self.lib = ctypes.CDLL(str(Path(".temp/files/benchmark-whisper.dylib").resolve()))
            self.lib.whisper_version.restype = ctypes.c_char_p
            self.lib.bench_load.argtypes = [ctypes.c_char_p, ctypes.c_bool]
            self.lib.bench_load.restype = ctypes.c_void_p
            self.lib.bench_run.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.c_int]
            self.lib.bench_run.restype = ctypes.c_int
            self.lib.whisper_full_n_segments.argtypes = [ctypes.c_void_p]
            self.lib.whisper_full_n_segments.restype = ctypes.c_int
            self.lib.whisper_full_get_segment_text.argtypes = [ctypes.c_void_p, ctypes.c_int]
            self.lib.whisper_full_get_segment_text.restype = ctypes.c_char_p
            self.model = self.lib.bench_load(str(path).encode(), device == "metal")
            if not self.model:
                raise RuntimeError("whisper.cpp context initialization failed")
            self.identity.update(path=str(path), dtype="q5_0" if "q5_0" in model else "f16-weights",
                                 version=self.lib.whisper_version().decode())
        elif engine == "sherpa-onnx":
            from ai_voice.stt.engines import sherpa_onnx
            self.model = sherpa_onnx.load_model()
            self.identity.update(repo=sherpa_onnx.MODEL_REPO, revision=sherpa_onnx.MODEL_REVISION,
                                 dtype="int8", version=version("sherpa-onnx"))
        else:
            import torch
            torch.set_num_threads(4)
            torch.set_num_interop_threads(1)
            torch.manual_seed(20261030)
            if engine == "sensevoice":
                from funasr import AutoModel
                path = Path.home() / ".cache/modelscope/hub/models/iic/SenseVoiceSmall"
                self.model = AutoModel(model=str(path), device="cpu", ncpu=4, disable_update=True,
                                       disable_pbar=True, disable_log=True, trust_remote_code=False)
                self.identity.update(path=str(path), dtype="fp32", version=version("funasr"))
            else:
                from ai_voice.stt.engines import funasr_models
                self.model = funasr_models.load_model(model)
                self.identity.update(profile=funasr_models.PROFILES[model], dtype="fp32", version=version("funasr"))

    def close(self):
        if self.engine == "whisper-cpp" and self.model:
            self.lib.whisper_free.argtypes = [ctypes.c_void_p]
            self.lib.whisper_free.restype = None
            self.lib.whisper_free(self.model)
            self.model = None

    def transcribe(self, samples):
        if self.engine == "faster-whisper":
            segments, info = self.model.transcribe(samples, beam_size=5, best_of=5, temperature=0,
                language=None, task="transcribe", vad_filter=False, condition_on_previous_text=False,
                word_timestamps=False)
            segments = list(segments)
            return " ".join(s.text.strip() for s in segments), {"language": info.language}
        if self.engine == "whisper-cpp":
            result = self.lib.bench_run(self.model, samples.ctypes.data_as(ctypes.POINTER(ctypes.c_float)), len(samples))
            if result:
                raise RuntimeError(f"whisper_full returned {result}")
            return " ".join(self.lib.whisper_full_get_segment_text(self.model, i).decode().strip()
                            for i in range(self.lib.whisper_full_n_segments(self.model))), {}
        if self.engine == "sherpa-onnx":
            stream = self.model.create_stream()
            stream.accept_waveform(16000, samples)
            self.model.decode_stream(stream)
            return stream.result.text, {"language": stream.result.lang}
        kwargs = dict(input=samples, cache={}, batch_size=1, disable_pbar=True, output_timestamp=False)
        if self.engine == "sensevoice":
            from funasr.utils.postprocess_utils import rich_transcription_postprocess
            raw = self.model.generate(**kwargs, language="auto", use_itn=True)
            text = raw[0].get("text", "") if raw else ""
            return rich_transcription_postprocess(text).strip(), {"raw_text": text}
        if self.engine == "fun-asr-nano":
            import torch
            kwargs.update(input=torch.from_numpy(samples), itn=True, hotwords=[], llm_dtype="fp32", max_length=256,
                          llm_kwargs={"do_sample": False})
        raw = self.model.generate(**kwargs)
        return raw[0].get("text", "").strip() if raw else "", {}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--manifest", default="data/input/fair-2026-10-30/manifest.json")
    parser.add_argument("--output", required=True)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    manifest_bytes = Path(args.manifest).read_bytes()
    cases = json.loads(manifest_bytes)["samples"]
    if args.limit:
        cases = cases[:args.limit]
    speed_cases = []
    for group, count in [("zh", 8), ("mixed", 8), ("en", 4)]:
        speed_cases.extend([case for case in cases if case["group"] == group][:count])
    prestart = time.perf_counter()
    arrays = {}
    for case in cases:
        assert hashlib.sha256(Path(case["audio"]).read_bytes()).hexdigest() == case["prepared_sha256"]
        samples, rate = sf.read(case["audio"], dtype="float32")
        assert rate == 16000 and samples.ndim == 1
        arrays[case["case_id"]] = np.ascontiguousarray(samples)
    pre_seconds = time.perf_counter() - prestart
    started = time.perf_counter()
    engine = Engine(args.engine, args.model, args.device)
    load_seconds = time.perf_counter() - started
    warm, rate = sf.read("data/input/zh-clean-001.wav", dtype="float32")
    started = time.perf_counter()
    engine.transcribe(np.ascontiguousarray(warm))
    warm_seconds = time.perf_counter() - started
    info = dict(**engine.identity, load_seconds=load_seconds, warm_seconds=warm_seconds,
        preload_seconds=pre_seconds, manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
        speed_rounds=args.rounds, sample_count=len(cases), speed_case_ids=[r["case_id"] for r in speed_cases],
        platform=platform.platform(),
        vad=False, language="auto", hotwords=False, extra_alignment=False,
        timeout_per_clip_seconds=600, package_versions={p: version(p) for p in ["numpy", "torch", "funasr", "ctranslate2"]})
    (out / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n")
    def timeout_handler(signum, frame):
        raise TimeoutError("Clip exceeded 600 seconds")
    signal.signal(signal.SIGALRM, timeout_handler)
    with (out / "rows.jsonl").open("w") as output:
        for repeat in range(args.rounds + 1):
            for case in (cases if repeat == 0 else speed_cases):
                started = time.perf_counter()
                cpu_started = time.process_time()
                signal.alarm(600)
                try:
                    text, metadata = engine.transcribe(arrays[case["case_id"]])
                    row = dict(case_id=case["case_id"], repeat=repeat, text=text, metadata=metadata,
                               seconds=time.perf_counter() - started, error=None)
                except Exception as error:
                    row = dict(case_id=case["case_id"], repeat=repeat, text=None,
                               seconds=time.perf_counter() - started, error=repr(error))
                finally:
                    signal.alarm(0)
                row["cpu_seconds"] = time.process_time() - cpu_started
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
                output.flush()
            print(f"ROUND {repeat + 1} complete", flush=True)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    info["peak_rss_mib"] = peak / (1024**2 if platform.system() == "Darwin" else 1024)
    engine.close()
    info["complete"] = True
    (out / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(info, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
