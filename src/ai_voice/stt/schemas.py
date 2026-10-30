from dataclasses import dataclass, field
from typing import Any


@dataclass
class Segment:
    start: float
    end: float
    text: str
    speaker: str | None = None


@dataclass
class Transcript:
    engine: str
    model: str
    source: str
    text: str
    segments: list[Segment] = field(default_factory=list)
    duration: float | None = None
    language: str | None = None
    language_probability: float | None = None
    elapsed_seconds: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
