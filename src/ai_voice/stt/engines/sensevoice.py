from __future__ import annotations

import time
import wave
from pathlib import Path
from typing import Any

from ai_voice.stt.schemas import Segment, Transcript


def load_model(model_name: str, device: str = "cpu") -> Any:
    from funasr import AutoModel

    return AutoModel(
        model=model_name,
        vad_model="fsmn-vad",
        vad_kwargs={"max_single_segment_time": 30000},
        device=device,
    )


def transcribe_with_model(
    source: Path,
    model: Any,
    model_name: str,
) -> Transcript:
    from funasr.utils.postprocess_utils import rich_transcription_postprocess

    started_at = time.perf_counter()
    result = model.generate(
        input=str(source),
        cache={},
        language="auto",
        use_itn=True,
        batch_size_s=60,
        merge_vad=True,
        merge_length_s=15,
    )
    elapsed = time.perf_counter() - started_at
    raw_text = result[0]["text"] if result and "text" in result[0] else ""
    text = rich_transcription_postprocess(raw_text).strip()
    duration = result[0].get("duration") if result and isinstance(result[0], dict) else None
    duration_seconds = float(duration) if duration else read_wav_duration(source)

    return Transcript(
        engine="sensevoice",
        model=model_name,
        source=str(source),
        text=text,
        segments=[Segment(start=0.0, end=duration_seconds or 0.0, text=text)] if text else [],
        duration=duration_seconds,
        language=None,
        language_probability=None,
        elapsed_seconds=elapsed,
    )


def read_wav_duration(source: Path) -> float | None:
    try:
        with wave.open(str(source), "rb") as wav_file:
            frame_count = wav_file.getnframes()
            frame_rate = wav_file.getframerate()
    except (EOFError, OSError, wave.Error):
        return None
    if frame_rate <= 0:
        return None
    return frame_count / frame_rate
