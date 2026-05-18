from __future__ import annotations

import argparse
import io
import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import soundfile as sf
from datasets import Audio, load_dataset


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_DIR = PROJECT_ROOT / "data" / "input"
TRANSCRIPTS_DIR = PROJECT_ROOT / "data" / "transcripts"
REPORTS_DIR = PROJECT_ROOT / "data" / "reports"


@dataclass(frozen=True)
class MaterialSpec:
    case_id: str
    dataset: str
    config: str | None
    split: str
    language: str
    source_url: str
    license: str
    max_duration: float | None = None
    rows_api: bool = False
    offset: int = 0


MATERIALS = [
    *[
        MaterialSpec(
            case_id=f"zh-clean-{index + 1:03}",
            dataset="TwinkStart/AISHELL-1",
            config="default",
            split="test",
            language="zh",
            source_url="https://huggingface.co/datasets/TwinkStart/AISHELL-1",
            license="AISHELL-1 derivative on Hugging Face; keep upstream dataset license with any redistributed sample",
            max_duration=20.0,
            rows_api=True,
            offset=index,
        )
        for index in range(5)
    ],
    *[
        MaterialSpec(
            case_id=f"en-clean-{index + 1:03}",
            dataset="hf-internal-testing/librispeech_asr_dummy",
            config="clean",
            split="validation",
            language="en",
            source_url="https://huggingface.co/datasets/hf-internal-testing/librispeech_asr_dummy",
            license="derived from LibriSpeech test fixtures; use only as a tiny engineering smoke test",
            max_duration=20.0,
            offset=index,
        )
        for index in range(3)
    ],
]


def normalize_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text.strip())
    return text


def load_first_audio(spec: MaterialSpec) -> dict[str, Any]:
    if spec.rows_api:
        return load_first_audio_from_rows_api(spec)

    kwargs: dict[str, Any] = {
        "path": spec.dataset,
        "split": spec.split,
    }
    if spec.config:
        kwargs["name"] = spec.config

    dataset = load_dataset(**kwargs)
    dataset = dataset.cast_column("audio", Audio(decode=False))

    for index, row in enumerate(dataset):
        if index < spec.offset:
            continue
        audio = row["audio"]
        audio_data, sample_rate = sf.read(io.BytesIO(audio["bytes"]))
        duration = len(audio_data) / sample_rate
        if spec.max_duration is None or duration <= spec.max_duration:
            return {
                "audio_data": audio_data,
                "sample_rate": sample_rate,
                "text": normalize_text(row["text"]),
                "duration": duration,
                "source_id": row.get("id") or row.get("file") or spec.case_id,
            }

    raise RuntimeError(f"No suitable sample found for {spec.case_id}")


def load_first_audio_from_rows_api(spec: MaterialSpec) -> dict[str, Any]:
    query = urllib.parse.urlencode(
        {
            "dataset": spec.dataset,
            "config": spec.config or "default",
            "split": spec.split,
            "length": 1,
            "offset": spec.offset,
        }
    )
    rows_url = f"https://datasets-server.huggingface.co/rows?{query}"
    with urllib.request.urlopen(rows_url, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))

    row = payload["rows"][0]["row"]
    audio_url = row["audio"][0]["src"]
    with urllib.request.urlopen(audio_url, timeout=60) as response:
        audio_bytes = response.read()

    audio_data, sample_rate = sf.read(io.BytesIO(audio_bytes))
    duration = len(audio_data) / sample_rate
    if spec.max_duration is not None and duration > spec.max_duration:
        raise RuntimeError(f"Rows API sample is too long for {spec.case_id}: {duration}s")

    return {
        "audio_data": audio_data,
        "sample_rate": sample_rate,
        "text": normalize_text(row["text"].replace(" ", "")),
        "duration": duration,
        "source_id": row.get("name") or row.get("WavPath") or spec.case_id,
        "source_offset": spec.offset,
    }


def write_material(spec: MaterialSpec, sample: dict[str, Any]) -> dict[str, Any]:
    audio_path = INPUT_DIR / f"{spec.case_id}.wav"
    transcript_path = TRANSCRIPTS_DIR / f"{spec.case_id}.txt"

    sf.write(audio_path, sample["audio_data"], sample["sample_rate"])
    transcript_path.write_text(sample["text"] + "\n", encoding="utf-8")

    return {
        "case_id": spec.case_id,
        "dataset": spec.dataset,
        "config": spec.config,
        "split": spec.split,
        "language": spec.language,
        "source_url": spec.source_url,
        "license": spec.license,
        "source_id": str(sample["source_id"]),
        "source_offset": spec.offset,
        "audio": str(audio_path.relative_to(PROJECT_ROOT)),
        "transcript": str(transcript_path.relative_to(PROJECT_ROOT)),
        "duration_seconds": round(float(sample["duration"]), 3),
        "sample_rate": int(sample["sample_rate"]),
    }


def write_manifest(records: list[dict[str, Any]]) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    manifest_json = REPORTS_DIR / "materials-manifest.json"
    manifest_md = REPORTS_DIR / "materials-manifest.md"

    manifest_json.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# Materials Manifest",
        "",
        "| case_id | language | dataset | duration | audio | transcript |",
        "|---------|----------|---------|----------|-------|------------|",
    ]
    for record in records:
        lines.append(
            "| {case_id} | {language} | {dataset} | {duration_seconds}s | {audio} | {transcript} |".format(
                **record
            )
        )

    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- This manifest records only the small local samples used for engineering smoke tests.",
            "- Keep the original dataset URL and license together with every copied sample.",
        ]
    )
    manifest_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--only",
        choices=[material.case_id for material in MATERIALS],
        nargs="*",
        help="Download only selected case ids",
    )
    args = parser.parse_args()

    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    selected = MATERIALS
    if args.only:
        selected = [material for material in MATERIALS if material.case_id in args.only]

    records = []
    for spec in selected:
        sample = load_first_audio(spec)
        records.append(write_material(spec, sample))

    write_manifest(records)
    print(f"Downloaded {len(records)} material sample(s)")


if __name__ == "__main__":
    main()
