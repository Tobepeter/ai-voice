#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
AUTO_PROMPT_TEXT_OUTPUT_ROOT = ROOT / "data" / "outputs" / "auto-prompt-text"

MODEL_ALIASES = {
    "0.6b": "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
    "0.6B": "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
    "1.7b": "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
    "1.7B": "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def resolve_project_path(path_text: str) -> Path:
    path = Path(path_text).expanduser()
    if path.is_absolute():
        return path.resolve()
    return (ROOT / path).resolve()


def resolve_model_name(model: str) -> str:
    return MODEL_ALIASES.get(model, model)


def model_slug(model: str) -> str:
    if model in MODEL_ALIASES:
        return model.lower()
    return model.split("/")[-1].replace("Qwen3-TTS-12Hz-", "").replace("-Base", "").lower()


def resolve_target_text(target_text_arg: str | None, tts_text_arg: str | None) -> tuple[str, str]:
    if target_text_arg and tts_text_arg:
        raise ValueError("Use either --target-text or --tts-text, not both")
    if tts_text_arg:
        return tts_text_arg.strip(), "inline"
    if target_text_arg:
        target_text_path = resolve_project_path(target_text_arg)
        return read_text(target_text_path), str(target_text_path)
    raise ValueError("Provide --target-text FILE or --tts-text TEXT")


def resolve_prompt_text(prompt_wav: Path, prompt_text_arg: str | None) -> tuple[Path, str]:
    if prompt_text_arg:
        return resolve_project_path(prompt_text_arg), "explicit"

    manual_text_path = prompt_wav.with_suffix(".txt")
    if manual_text_path.exists():
        return manual_text_path, "manual-same-name"

    auto_text_path = prompt_wav.with_suffix(".auto.txt")
    if auto_text_path.exists():
        return auto_text_path, "auto-cache"

    generated_text = transcribe_prompt_wav(prompt_wav)
    auto_text_path.write_text(generated_text.strip() + "\n", encoding="utf-8")
    return auto_text_path, "auto-sensevoice"


def transcribe_prompt_wav(prompt_wav: Path) -> str:
    AUTO_PROMPT_TEXT_OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    command = [
        "uv",
        "run",
        "ai-voice",
        "transcribe",
        "--engine",
        "sensevoice",
        "--model",
        "iic/SenseVoiceSmall",
        "--output-root",
        str(AUTO_PROMPT_TEXT_OUTPUT_ROOT.relative_to(ROOT)),
        str(prompt_wav),
    ]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            "SenseVoice auto prompt_text failed\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )

    generated_output = (
        AUTO_PROMPT_TEXT_OUTPUT_ROOT
        / "sensevoice"
        / "small"
        / f"{prompt_wav.stem}.txt"
    )
    if not generated_output.exists():
        raise FileNotFoundError(f"Missing auto prompt_text output: {generated_output}")
    text = read_text(generated_output)
    if not text:
        raise RuntimeError(f"SenseVoice auto prompt_text is empty: {generated_output}")
    return text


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


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a Qwen3-TTS voice cloning test.")
    parser.add_argument("--model", default="0.6b", help="0.6b, 1.7b, or a Hugging Face model id")
    parser.add_argument("--prompt-wav", required=True)
    parser.add_argument("--prompt-text")
    parser.add_argument("--target-text")
    parser.add_argument("--tts-text")
    parser.add_argument("--output", required=True)
    parser.add_argument("--language", default="Chinese")
    parser.add_argument("--device", default="auto", help="auto, cpu, mps, cuda:0")
    parser.add_argument("--dtype", default="auto", choices=["auto", "float32", "float16", "bfloat16"])
    parser.add_argument("--x-vector-only", action="store_true")
    parser.add_argument("--non-streaming-mode", action=argparse.BooleanOptionalAction, default=False)
    args = parser.parse_args()

    prompt_wav = resolve_project_path(args.prompt_wav)
    prompt_text_path, prompt_text_source = resolve_prompt_text(prompt_wav, args.prompt_text)
    target_text, target_text_source = resolve_target_text(args.target_text, args.tts_text)
    output_path = resolve_project_path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    prompt_text = read_text(prompt_text_path)
    model_name = resolve_model_name(args.model)

    import soundfile as sf
    from qwen_tts import Qwen3TTSModel

    device = resolve_device(args.device)
    dtype = resolve_dtype(args.dtype, device)

    started_at = time.perf_counter()
    model = Qwen3TTSModel.from_pretrained(
        model_name,
        device_map=device,
        dtype=dtype,
    )
    loaded_at = time.perf_counter()

    wavs, sample_rate = model.generate_voice_clone(
        text=target_text,
        language=args.language,
        ref_audio=str(prompt_wav),
        ref_text=None if args.x_vector_only else prompt_text,
        x_vector_only_mode=args.x_vector_only,
        non_streaming_mode=args.non_streaming_mode,
    )
    generated_at = time.perf_counter()

    if not wavs:
        raise RuntimeError("Qwen3-TTS produced no audio")

    sf.write(str(output_path), wavs[0], sample_rate)
    finished_at = time.perf_counter()

    meta = {
        "engine": "qwen3-tts",
        "model": args.model,
        "model_id": model_name,
        "model_slug": model_slug(args.model),
        "prompt_wav": str(prompt_wav),
        "prompt_text": str(prompt_text_path),
        "prompt_text_source": prompt_text_source,
        "target_text": target_text_source,
        "target_text_content": target_text,
        "output": str(output_path),
        "sample_rate": sample_rate,
        "duration_sec": round(wav_duration(wavs[0], sample_rate), 3),
        "load_sec": round(loaded_at - started_at, 3),
        "generate_sec": round(generated_at - loaded_at, 3),
        "write_sec": round(finished_at - generated_at, 3),
        "total_sec": round(finished_at - started_at, 3),
        "language": args.language,
        "device": device,
        "dtype": str(dtype).replace("torch.", ""),
        "x_vector_only": args.x_vector_only,
        "non_streaming_mode": args.non_streaming_mode,
        "cache": "huggingface",
    }
    output_path.with_suffix(".json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
