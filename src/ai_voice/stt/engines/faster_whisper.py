from __future__ import annotations

import time
from pathlib import Path

from faster_whisper import WhisperModel

from ai_voice.stt.schemas import Segment, Transcript


def load_model(
    model_name: str,
    device: str = "cpu",
    compute_type: str = "int8",
) -> WhisperModel:
    return WhisperModel(model_name, device=device, compute_type=compute_type)


def transcribe_file(
    source: Path,
    model_name: str,
    device: str = "cpu",
    compute_type: str = "int8",
    beam_size: int = 5,
) -> Transcript:
    model = load_model(model_name, device=device, compute_type=compute_type)
    return transcribe_with_model(source, model, model_name, beam_size=beam_size)


def transcribe_with_model(
    source: Path,
    model: WhisperModel,
    model_name: str,
    beam_size: int = 5,
) -> Transcript:
    started_at = time.perf_counter()
    segments_iter, info = model.transcribe(str(source), beam_size=beam_size)
    segments = [
        Segment(start=segment.start, end=segment.end, text=segment.text.strip())
        for segment in segments_iter
    ]
    elapsed = time.perf_counter() - started_at
    text = " ".join(segment.text for segment in segments).strip()

    return Transcript(
        engine="faster-whisper",
        model=model_name,
        source=str(source),
        text=text,
        segments=segments,
        duration=info.duration,
        language=info.language,
        language_probability=info.language_probability,
        elapsed_seconds=elapsed,
    )
