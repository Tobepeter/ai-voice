#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "voice-design" / "qwen3-tts-characters.yaml"
VALIDATION_ROOT = ROOT / "data" / "outputs" / "voice-cloning-validation" / "sensevoice" / "qwen3-tts-voice-design"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def resolve_project_path(path_text: str) -> Path:
    path = Path(path_text).expanduser()
    if path.is_absolute():
        return path.resolve()
    return (ROOT / path).resolve()


def resolve_device(device_arg: str) -> str:
    if device_arg != "auto":
        return device_arg

    import torch

    if torch.cuda.is_available():
        return "cuda:0"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def resolve_dtype(dtype_arg: str, device: str) -> Any:
    import torch

    if dtype_arg == "float32":
        return torch.float32
    if dtype_arg == "float16":
        return torch.float16
    if dtype_arg == "bfloat16":
        return torch.bfloat16
    if device.startswith("cuda"):
        return torch.bfloat16
    if device == "mps":
        return torch.float16
    return torch.float32


def wav_duration(audio: Any, sample_rate: int) -> float:
    return float(len(audio)) / float(sample_rate)


def transcribe_outputs(outputs: list[Path]) -> None:
    if not outputs:
        return
    for output in outputs:
        case_id = output.parent.name
        output_root = VALIDATION_ROOT / case_id
        command = [
            "uv",
            "run",
            "ai-voice",
            "transcribe",
            str(output),
            "--engine",
            "sensevoice",
            "--model",
            "iic/SenseVoiceSmall",
            "--device",
            "cpu",
            "--output-root",
            str(output_root.relative_to(ROOT)),
        ]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(
                f"SenseVoice validation failed for {case_id}\n"
                f"stdout:\n{result.stdout}\n"
                f"stderr:\n{result.stderr}"
            )
        generated_root = output_root / "sensevoice" / "small"
        generated = generated_root / f"{output.stem}.txt"
        if generated.exists():
            (output.parent / "sensevoice.txt").write_text(
                read_text(generated) + "\n",
                encoding="utf-8",
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Qwen3-TTS VoiceDesign character auditions.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--device")
    parser.add_argument("--dtype", choices=["auto", "float32", "float16", "bfloat16"])
    parser.add_argument("--skip-validation", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config_path = resolve_project_path(args.config)
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    output_root = resolve_project_path(config["output_root"])
    default_text = read_text(resolve_project_path(config["default_text"]))
    cases = list(config["characters"])
    if args.case:
        wanted = set(args.case)
        cases = [case for case in cases if case["id"] in wanted]
    if args.limit is not None:
        cases = cases[: args.limit]
    if not cases:
        raise SystemExit("No voice design cases selected")

    device = resolve_device(args.device or config.get("device", "auto"))
    dtype = resolve_dtype(args.dtype or config.get("dtype", "auto"), device)
    model_id = config["model"]

    if args.dry_run:
        print(
            json.dumps(
                {
                    "config": str(config_path.relative_to(ROOT)),
                    "model": model_id,
                    "device": device,
                    "dtype": str(dtype).replace("torch.", ""),
                    "cases": [case["id"] for case in cases],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    import soundfile as sf
    from qwen_tts import Qwen3TTSModel

    started_at = time.perf_counter()
    model = Qwen3TTSModel.from_pretrained(
        model_id,
        device_map=device,
        dtype=dtype,
    )
    loaded_at = time.perf_counter()

    results = []
    outputs = []
    for index, case in enumerate(cases, start=1):
        case_started_at = time.perf_counter()
        text = case.get("text") or default_text
        language = case.get("language") or config.get("default_language", "Chinese")
        case_dir = output_root / case["id"]
        case_dir.mkdir(parents=True, exist_ok=True)
        output_path = case_dir / "audition.wav"

        print(f"[{index}/{len(cases)}] {case['id']} -> {output_path.relative_to(ROOT)}", flush=True)
        wavs, sample_rate = model.generate_voice_design(
            text=text,
            language=language,
            instruct=case["instruct"],
            non_streaming_mode=True,
        )
        generated_at = time.perf_counter()
        if not wavs:
            raise RuntimeError(f"Qwen3-TTS VoiceDesign produced no audio for {case['id']}")

        sf.write(str(output_path), wavs[0], sample_rate)
        finished_at = time.perf_counter()
        meta = {
            "engine": "qwen3-tts-voice-design",
            "case_id": case["id"],
            "name": case.get("name"),
            "model": model_id,
            "language": language,
            "text": text,
            "instruct": case["instruct"],
            "output": str(output_path.relative_to(ROOT)),
            "sample_rate": sample_rate,
            "duration_sec": round(wav_duration(wavs[0], sample_rate), 3),
            "load_sec": round(loaded_at - started_at, 3) if index == 1 else 0,
            "generate_sec": round(generated_at - case_started_at, 3),
            "write_sec": round(finished_at - generated_at, 3),
            "total_case_sec": round(finished_at - case_started_at, 3),
            "device": device,
            "dtype": str(dtype).replace("torch.", ""),
            "cache": "huggingface",
        }
        (case_dir / "audition.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        results.append(meta)
        outputs.append(output_path)

    if not args.skip_validation:
        transcribe_outputs(outputs)

    payload = {
        "config": str(config_path.relative_to(ROOT)),
        "model": model_id,
        "model_load_sec": round(loaded_at - started_at, 3),
        "elapsed_sec": round(time.perf_counter() - started_at, 3),
        "results": results,
    }
    output_root.mkdir(parents=True, exist_ok=True)
    (output_root / "run-results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
