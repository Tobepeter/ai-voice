from dataclasses import dataclass, field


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
