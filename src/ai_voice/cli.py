from __future__ import annotations

import argparse
from pathlib import Path

from ai_voice.stt.engines import faster_whisper, funasr_models, sensevoice, sherpa_onnx, whisper_cpp
from ai_voice.stt.output import write_transcript_outputs


def main() -> None:
    parser = argparse.ArgumentParser(prog="ai-voice")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("version", help="Show package version")
    transcribe_parser = subparsers.add_parser("transcribe", help="Transcribe audio files")
    transcribe_parser.add_argument("inputs", nargs="+", type=Path)
    transcribe_parser.add_argument(
        "--engine",
        default="faster-whisper",
        choices=["faster-whisper", "sensevoice", "whisper-cpp", "sherpa-onnx", "paraformer", "fun-asr-nano"],
    )
    transcribe_parser.add_argument("--model", default=None)
    transcribe_parser.add_argument("--device", default="cpu")
    transcribe_parser.add_argument("--compute-type", default="int8")
    transcribe_parser.add_argument("--output-root", type=Path, default=Path("data/outputs"))
    args = parser.parse_args()

    if args.command == "version":
        print("ai-voice 0.1.0")
        return
    if args.command == "transcribe":
        model_name = args.model or default_model_for_engine(args.engine)
        if args.engine == "faster-whisper":
            model = faster_whisper.load_model(
                model_name=model_name,
                device=args.device,
                compute_type=args.compute_type,
            )
            transcribe = lambda source: faster_whisper.transcribe_with_model(
                source=source,
                model=model,
                model_name=model_name,
            )
        elif args.engine == "sensevoice":
            model = sensevoice.load_model(model_name=model_name, device=args.device)
            transcribe = lambda source: sensevoice.transcribe_with_model(
                source=source,
                model=model,
                model_name=model_name,
            )
        elif args.engine in ("paraformer", "fun-asr-nano"):
            if model_name != default_model_for_engine(args.engine):
                parser.error(f"{args.engine} requires --model {default_model_for_engine(args.engine)}")
            model = funasr_models.load_model(model_name=model_name, device=args.device)
            transcribe = lambda source: funasr_models.transcribe_with_model(
                source=source, model=model, model_name=model_name,
            )
        elif args.engine == "sherpa-onnx":
            model = sherpa_onnx.load_model(model_name=model_name, device=args.device)
            transcribe = lambda source: sherpa_onnx.transcribe_with_model(
                source=source, model=model, model_name=model_name,
            )
        else:
            model = whisper_cpp.load_model(model_name=model_name)
            transcribe = lambda source: whisper_cpp.transcribe_with_model(
                source=source,
                model=model,
                model_name=model_name,
                device=args.device,
            )

        for source in args.inputs:
            transcript = transcribe(source)
            output_dir = args.output_root / args.engine / normalize_model_dir(model_name)
            write_transcript_outputs(transcript, output_dir)
            print(f"{source} -> {output_dir / (source.stem + '.txt')}")
        return

    parser.print_help()


def default_model_for_engine(engine: str) -> str:
    if engine == "faster-whisper":
        return "base"
    if engine == "sensevoice":
        return "iic/SenseVoiceSmall"
    if engine == "whisper-cpp":
        return "base"
    if engine == "sherpa-onnx":
        return sherpa_onnx.DEFAULT_MODEL
    if engine == "paraformer":
        return "paraformer-zh"
    if engine == "fun-asr-nano":
        return "fun-asr-nano-2512"
    raise ValueError(f"Unsupported engine: {engine}")


def normalize_model_dir(model_name: str) -> str:
    return model_name.split("/")[-1].replace("SenseVoiceSmall", "small").lower()
