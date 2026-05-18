from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from ai_voice.stt.schemas import Transcript


def write_transcript_outputs(transcript: Transcript, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    case_id = Path(transcript.source).stem

    (output_dir / f"{case_id}.txt").write_text(transcript.text + "\n", encoding="utf-8")
    (output_dir / f"{case_id}.json").write_text(
        json.dumps(asdict(transcript), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / f"{case_id}.srt").write_text(format_srt(transcript), encoding="utf-8")


def format_srt(transcript: Transcript) -> str:
    blocks = []
    for index, segment in enumerate(transcript.segments, start=1):
        blocks.append(
            "\n".join(
                [
                    str(index),
                    f"{format_srt_time(segment.start)} --> {format_srt_time(segment.end)}",
                    segment.text,
                ]
            )
        )
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def format_srt_time(seconds: float) -> str:
    milliseconds = int(round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"
