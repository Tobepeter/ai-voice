from __future__ import annotations

import json
import subprocess
import tempfile
import time
from pathlib import Path

from ai_voice.stt.schemas import Segment, Transcript

HF_REPO_ID = "ggerganov/whisper.cpp"
MODEL_FILES = {
    "tiny": "ggml-tiny.bin",
    "base": "ggml-base.bin",
    "small": "ggml-small.bin",
    "medium": "ggml-medium.bin",
    "large-v1": "ggml-large-v1.bin",
    "large-v2": "ggml-large-v2.bin",
    "large-v3": "ggml-large-v3.bin",
    "large-v3-turbo": "ggml-large-v3-turbo.bin",
}


def load_model(model_name: str) -> Path:
    if Path(model_name).exists():
        return Path(model_name)

    model_file = MODEL_FILES.get(model_name, model_name)
    if not model_file.endswith(".bin"):
        model_file = f"ggml-{model_file}.bin"

    result = subprocess.run(
        ["hf", "download", HF_REPO_ID, model_file],
        check=True,
        capture_output=True,
        text=True,
    )
    return parse_hf_download_path(result.stdout)


def transcribe_with_model(
    source: Path,
    model: Path,
    model_name: str,
    device: str = "auto",
    language: str = "auto",
) -> Transcript:
    with tempfile.TemporaryDirectory(prefix="ai-voice-whisper-cpp-") as temp_dir:
        output_prefix = Path(temp_dir) / source.stem
        command = [
            "whisper-cli",
            "-m",
            str(model),
            "-f",
            str(source),
            "-l",
            language,
            "-otxt",
            "-osrt",
            "-oj",
            "-of",
            str(output_prefix),
            "-np",
        ]
        if device == "cpu":
            command.append("--no-gpu")

        started_at = time.perf_counter()
        subprocess.run(command, check=True, capture_output=True, text=True)
        elapsed = time.perf_counter() - started_at

        raw = json.loads((output_prefix.with_suffix(".json")).read_text(encoding="utf-8"))

    segments = [
        Segment(
            start=item["offsets"]["from"] / 1000,
            end=item["offsets"]["to"] / 1000,
            text=item["text"].strip(),
        )
        for item in raw.get("transcription", [])
    ]
    text = " ".join(segment.text for segment in segments).strip()
    duration = segments[-1].end if segments else None

    return Transcript(
        engine="whisper-cpp",
        model=model_name,
        source=str(source),
        text=text,
        segments=segments,
        duration=duration,
        language=raw.get("result", {}).get("language"),
        language_probability=None,
        elapsed_seconds=elapsed,
    )


def parse_hf_download_path(stdout: str) -> Path:
    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    if not lines:
        raise RuntimeError("hf download did not return a model path")

    last_line = lines[-1]
    if last_line.startswith("path="):
        last_line = last_line.removeprefix("path=")
    path = Path(last_line)
    if not path.exists():
        raise FileNotFoundError(f"hf download returned a missing path: {path}")
    return path
