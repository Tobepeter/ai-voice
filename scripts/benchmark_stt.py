"""固定短样本的本机对照；每个引擎单独进程运行，模型只加载一次。"""
from __future__ import annotations

import argparse
import json
import platform
import resource
import time
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

from ai_voice.eval.metrics import cer
from ai_voice.cli import default_model_for_engine
from ai_voice.stt.engines import funasr_models, sensevoice, sherpa_onnx
from ai_voice.stt.output import write_transcript_outputs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=["sensevoice", "sherpa-onnx", "paraformer", "fun-asr-nano"], required=True)
    args = parser.parse_args()
    engine = {"sensevoice": sensevoice, "sherpa-onnx": sherpa_onnx}.get(args.engine, funasr_models)
    model_name = default_model_for_engine(args.engine)
    model_dir = "small" if args.engine == "sensevoice" else model_name
    output_dir = Path("data/outputs/stt-comparison") / args.engine / model_dir
    started = time.perf_counter()
    model = engine.load_model(model_name, device="cpu")
    load_seconds = time.perf_counter() - started
    rows = []
    for source in sorted(Path("data/input").glob("*-clean-*.wav")):
        result = engine.transcribe_with_model(source, model, model_name)
        write_transcript_outputs(result, output_dir)
        reference = (Path("data/transcripts") / source.with_suffix(".txt").name).read_text().strip()
        rows.append({
            "case": source.stem,
            "reference": reference,
            "cer": cer(reference, result.text),
            "transcript": asdict(result),
        })
        print(source.stem, result.text, flush=True)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if platform.system() != "Darwin":
        peak *= 1024
    zh_scores = [row["cer"] for row in rows if row["case"].startswith("zh-")]
    report = {
        "engine": args.engine,
        "model": model_name,
        "package_version": version("sherpa-onnx" if args.engine == "sherpa-onnx" else "funasr"),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "load_seconds": load_seconds,
        "inference_seconds": sum(row["transcript"]["elapsed_seconds"] for row in rows),
        "audio_seconds": sum(row["transcript"]["duration"] or 0 for row in rows),
        "peak_rss_mib": peak / 1024**2,
        "mean_zh_cer": sum(zh_scores) / len(zh_scores) if zh_scores else None,
        "notes": "单轮 CPU 短样本；加载含库初始化/缓存检查；sensevoice 带 VAD，其余无 VAD 且音频预读；CER 未统一中文数字与阿拉伯数字",
        "rows": rows,
    }
    (output_dir / "benchmark.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
