from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ai_voice.stt.schemas import Segment, Transcript

MODEL_REPO = "csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17"
MODEL_REVISION = "2365baeacb507f821a0c8120fcee3d484dba7a07"
DEFAULT_MODEL = "sensevoice-int8-2024-07-17"


def load_model(model_name: str = DEFAULT_MODEL, device: str = "cpu", local_only: bool = False) -> Any:
    import sherpa_onnx
    from huggingface_hub import snapshot_download
    from huggingface_hub.errors import LocalEntryNotFoundError

    if model_name != DEFAULT_MODEL:
        raise ValueError(f"Supported sherpa-onnx model: {DEFAULT_MODEL}")
    if device not in ("cpu", "auto"):
        raise ValueError("This sherpa-onnx adapter currently supports CPU only")
    files = ["model.int8.onnx", "tokens.txt", "LICENSE"]
    try:
        model_dir = Path(snapshot_download(
            repo_id=MODEL_REPO, revision=MODEL_REVISION, allow_patterns=files, local_files_only=True,
        ))
    except LocalEntryNotFoundError:
        model_dir = None
    if model_dir is None or not all((model_dir / name).is_file() for name in files):
        if local_only:
            raise FileNotFoundError(f"缺少本地模型：{MODEL_REPO}@{MODEL_REVISION}")
        model_dir = Path(snapshot_download(
            repo_id=MODEL_REPO, revision=MODEL_REVISION, allow_patterns=files,
        ))
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(model_dir / "model.int8.onnx"),
        tokens=str(model_dir / "tokens.txt"),
        num_threads=4,
        provider="cpu",
        language="auto",
        use_itn=True,
    )


def transcribe_with_model(
    source: Path, model: Any, model_name: str = DEFAULT_MODEL,
) -> Transcript:
    import soundfile as sf

    info = sf.info(source)
    if info.samplerate != 16000:
        raise ValueError("sherpa-onnx first-run input must be 16 kHz; resample first")
    if info.frames == 0 or info.duration > 30:
        raise ValueError("sherpa-onnx first-run input must be nonempty and <= 30 s; segment first")
    samples, sample_rate = sf.read(source, dtype="float32", always_2d=True)
    samples = samples.mean(axis=1)
    started_at = time.perf_counter()
    stream = model.create_stream()
    stream.accept_waveform(sample_rate, samples)
    model.decode_stream(stream)
    elapsed = time.perf_counter() - started_at
    result = stream.result
    raw = {
        name: getattr(result, name)
        for name in (
            "text", "lang", "emotion", "event", "tokens", "timestamps",
            "durations", "words", "ys_log_probs", "segment_texts",
            "segment_timestamps", "segment_durations",
        )
        if hasattr(result, name)
    }
    text = raw.get("text", "").strip()
    language = raw.get("lang", "").removeprefix("<|").removesuffix("|>") or None
    return Transcript(
        engine="sherpa-onnx",
        model=model_name,
        source=str(source),
        text=text,
        # Token timestamps are points; sentence boundaries have not been validated.
        segments=[Segment(start=0.0, end=info.duration, text=text)] if text else [],
        duration=info.duration,
        language=language,
        elapsed_seconds=elapsed,
        metadata={
            "model_repo": MODEL_REPO,
            "model_revision": MODEL_REVISION,
            "provider": "cpu",
            "num_threads": 4,
            "use_itn": True,
            "segmentation": "whole_clip",
            "raw_result": raw,
        },
    )
