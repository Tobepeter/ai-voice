#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
COSYVOICE_DIR = ROOT / "external" / "CosyVoice"
AUTO_PROMPT_TEXT_OUTPUT_ROOT = ROOT / "data" / "outputs" / "auto-prompt-text"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def resolve_project_path(path_text: str) -> Path:
    path = Path(path_text).expanduser()
    if path.is_absolute():
        return path.resolve()
    return (ROOT / path).resolve()


def resolve_target_text(target_text_arg: str | None, tts_text_arg: str | None) -> tuple[str, str]:
    if target_text_arg and tts_text_arg:
        raise ValueError("Use either --target-text or --tts-text, not both")
    if tts_text_arg:
        return tts_text_arg.strip(), "inline"
    if target_text_arg:
        target_text_path = resolve_project_path(target_text_arg)
        return read_text(target_text_path), str(target_text_path)
    raise ValueError("Provide --target-text FILE or --tts-text TEXT")


def resolve_optional_text(path_arg: str | None, text_arg: str | None, label: str) -> tuple[str, str]:
    if path_arg and text_arg:
        raise ValueError(f"Use either --{label}-file or --{label}, not both")
    if text_arg:
        return text_arg.strip(), "inline"
    if path_arg:
        text_path = resolve_project_path(path_arg)
        return read_text(text_path), str(text_path)
    raise ValueError(f"Provide --{label}-file FILE or --{label} TEXT")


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


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a CosyVoice zero-shot voice cloning test.")
    parser.add_argument("--model-dir", default="pretrained_models/CosyVoice2-0.5B")
    parser.add_argument("--mode", choices=["zero-shot", "cross-lingual", "instruct"], default="zero-shot")
    parser.add_argument("--prompt-wav", required=True)
    parser.add_argument("--prompt-text")
    parser.add_argument("--prompt-prefix", default="")
    parser.add_argument("--target-text")
    parser.add_argument("--tts-text")
    parser.add_argument("--instruction")
    parser.add_argument("--instruction-file")
    parser.add_argument("--output", required=True)
    parser.add_argument("--text-frontend", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--stream", action=argparse.BooleanOptionalAction, default=False)
    args = parser.parse_args()

    prompt_wav = resolve_project_path(args.prompt_wav)
    target_text, target_text_source = resolve_target_text(args.target_text, args.tts_text)
    output_path = resolve_project_path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    prompt_text_path = None
    prompt_text_source = None
    prompt_text = ""
    instruction = ""
    instruction_source = None
    if args.mode == "zero-shot":
        prompt_text_path, prompt_text_source = resolve_prompt_text(prompt_wav, args.prompt_text)
        prompt_text = args.prompt_prefix + read_text(prompt_text_path)
    elif args.mode == "instruct":
        instruction, instruction_source = resolve_optional_text(
            args.instruction_file,
            args.instruction,
            "instruction",
        )

    sys.path.insert(0, str(COSYVOICE_DIR))
    sys.path.insert(0, str(COSYVOICE_DIR / "third_party" / "Matcha-TTS"))
    os.chdir(COSYVOICE_DIR)

    import torch
    import torchaudio
    from cosyvoice.cli.cosyvoice import AutoModel

    started_at = time.perf_counter()
    model = AutoModel(model_dir=args.model_dir, load_trt=False, fp16=False)
    loaded_at = time.perf_counter()

    if args.mode == "zero-shot":
        generation = model.inference_zero_shot(
            target_text,
            prompt_text,
            str(prompt_wav),
            stream=args.stream,
            speed=args.speed,
            text_frontend=args.text_frontend,
        )
    elif args.mode == "cross-lingual":
        generation = model.inference_cross_lingual(
            target_text,
            str(prompt_wav),
            stream=args.stream,
            speed=args.speed,
            text_frontend=args.text_frontend,
        )
    else:
        generation = model.inference_instruct2(
            target_text,
            instruction,
            str(prompt_wav),
            stream=args.stream,
            speed=args.speed,
            text_frontend=args.text_frontend,
        )

    chunks = []
    for item in generation:
        chunks.append(item["tts_speech"].detach().cpu())

    if not chunks:
        raise RuntimeError("CosyVoice produced no audio chunks")

    speech = torch.cat(chunks, dim=1) if len(chunks) > 1 else chunks[0]
    torchaudio.save(str(output_path), speech, model.sample_rate)
    finished_at = time.perf_counter()

    duration_sec = speech.shape[1] / model.sample_rate
    meta = {
        "engine": "cosyvoice",
        "mode": args.mode,
        "model_dir": args.model_dir,
        "prompt_wav": str(prompt_wav),
        "prompt_text": str(prompt_text_path) if prompt_text_path else None,
        "prompt_text_source": prompt_text_source,
        "prompt_prefix": args.prompt_prefix,
        "instruction": instruction_source,
        "instruction_content": instruction or None,
        "target_text": target_text_source,
        "target_text_content": target_text,
        "output": str(output_path),
        "sample_rate": model.sample_rate,
        "chunks": len(chunks),
        "duration_sec": round(duration_sec, 3),
        "load_sec": round(loaded_at - started_at, 3),
        "generate_sec": round(finished_at - loaded_at, 3),
        "total_sec": round(finished_at - started_at, 3),
        "text_frontend": args.text_frontend,
        "speed": args.speed,
        "stream": args.stream,
    }
    output_path.with_suffix(".json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
