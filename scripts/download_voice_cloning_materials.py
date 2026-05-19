from __future__ import annotations

import argparse
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import soundfile as sf


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_REPO = "shenyunhang/AISHELL-3"
DATASET_REVISION = "e1af0fa23933585f1844b3c07b71006f86589bab"
SOURCE_URL = "https://huggingface.co/datasets/shenyunhang/AISHELL-3"
LICENSE = "Apache-2.0; keep AISHELL-3 upstream license and source URL with copied samples"

INPUT_ROOT = PROJECT_ROOT / "data" / "input" / "voice-cloning"
REFS_ROOT = INPUT_ROOT / "refs"
TEXTS_ROOT = INPUT_ROOT / "texts"
TRANSCRIPTS_ROOT = PROJECT_ROOT / "data" / "transcripts" / "voice-cloning" / "refs"
REPORTS_ROOT = PROJECT_ROOT / "data" / "reports"

TARGET_TEXTS = {
    "zh-basic": "这是一段中文声音克隆测试，用来观察音色相似度、自然度、停顿和咬字",
    "zh-long": "今天我们验证一个本地语音生成模型，看它是否能稳定读出较长句子，并保持自然的语速和停顿",
    "zh-mixed": "这个项目会对比 CosyVoice、OpenVoice 和 GPT-SoVITS，并观察 WebGL、STT、TTS 和 2026 这些词的发音",
    "en-basic": "This is a public voice cloning baseline for checking speaker similarity and pronunciation",
}


@dataclass
class Utterance:
    wav_name: str
    speaker_id: str
    text: str
    hf_path: str
    local_path: Path | None = None
    duration_seconds: float | None = None
    sample_rate: int | None = None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--speaker-id", default="SSB0005")
    parser.add_argument("--split", default="train", choices=["train", "test"])
    parser.add_argument("--durations", default="10,30,60")
    parser.add_argument("--max-utterances", type=int, default=80)
    args = parser.parse_args()

    target_durations = [float(item) for item in args.durations.split(",") if item.strip()]
    max_target_duration = max(target_durations)
    speaker_id = args.speaker_id

    create_directories()
    write_target_texts()

    content_path = hf_download(f"{args.split}/content.txt")
    utterances = parse_content(content_path, args.split, speaker_id)[: args.max_utterances]
    if not utterances:
        raise RuntimeError(f"No utterances found for speaker {speaker_id} in {args.split}")

    downloaded = download_until_duration(utterances, max_target_duration)
    records = []
    for duration in target_durations:
        records.append(write_reference(duration, downloaded, args.split, speaker_id))

    write_manifest(records, speaker_id, args.split)
    print(f"Wrote {len(records)} voice cloning reference material(s) for {speaker_id}")


def create_directories() -> None:
    REFS_ROOT.mkdir(parents=True, exist_ok=True)
    TEXTS_ROOT.mkdir(parents=True, exist_ok=True)
    TRANSCRIPTS_ROOT.mkdir(parents=True, exist_ok=True)
    REPORTS_ROOT.mkdir(parents=True, exist_ok=True)


def write_target_texts() -> None:
    for case_id, text in TARGET_TEXTS.items():
        (TEXTS_ROOT / f"{case_id}.txt").write_text(text + "\n", encoding="utf-8")


def hf_download(repo_path: str) -> Path:
    result = subprocess.run(
        [
            "hf",
            "download",
            DATASET_REPO,
            repo_path,
            "--repo-type",
            "dataset",
            "--revision",
            DATASET_REVISION,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return parse_hf_download_path(result.stdout)


def parse_hf_download_path(stdout: str) -> Path:
    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    if not lines:
        raise RuntimeError("hf download did not return a path")
    path_text = lines[-1].removeprefix("path=")
    path = Path(path_text)
    if not path.exists():
        raise FileNotFoundError(f"hf download returned a missing path: {path}")
    return path


def parse_content(content_path: Path, split: str, speaker_id: str) -> list[Utterance]:
    utterances = []
    for line in content_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        wav_name, marked_text = line.split("\t", maxsplit=1)
        current_speaker = wav_name[:7]
        if current_speaker != speaker_id:
            continue
        utterances.append(
            Utterance(
                wav_name=wav_name,
                speaker_id=current_speaker,
                text=extract_chinese_text(marked_text),
                hf_path=f"{split}/wav/{current_speaker}/{wav_name}",
            )
        )
    return utterances


def extract_chinese_text(marked_text: str) -> str:
    tokens = marked_text.split()
    return "".join(tokens[index] for index in range(0, len(tokens), 2))


def download_utterance(utterance: Utterance) -> Utterance:
    local_path = hf_download(utterance.hf_path)
    audio, sample_rate = sf.read(local_path)
    utterance.local_path = local_path
    utterance.duration_seconds = len(audio) / sample_rate
    utterance.sample_rate = sample_rate
    return utterance


def download_until_duration(utterances: list[Utterance], target_duration: float) -> list[Utterance]:
    downloaded = []
    total_duration = 0.0
    for utterance in utterances:
        downloaded_utterance = download_utterance(utterance)
        downloaded.append(downloaded_utterance)
        total_duration += float(downloaded_utterance.duration_seconds or 0.0)
        print(
            "downloaded {wav_name} ({duration:.2f}s), accumulated {total:.2f}s".format(
                wav_name=downloaded_utterance.wav_name,
                duration=float(downloaded_utterance.duration_seconds or 0.0),
                total=total_duration,
            )
        )
        if total_duration >= target_duration:
            return downloaded

    raise RuntimeError(
        f"Only accumulated {total_duration:.2f}s, below target {target_duration:.2f}s"
    )


def write_reference(
    target_duration: float,
    utterances: list[Utterance],
    split: str,
    speaker_id: str,
) -> dict[str, object]:
    selected: list[Utterance] = []
    audio_chunks = []
    sample_rate = None
    total_duration = 0.0

    for utterance in utterances:
        audio, current_sample_rate = sf.read(utterance.local_path)
        if sample_rate is None:
            sample_rate = current_sample_rate
        if current_sample_rate != sample_rate:
            raise RuntimeError(
                f"Unexpected sample rate for {utterance.wav_name}: {current_sample_rate} != {sample_rate}"
            )

        selected.append(utterance)
        audio_chunks.append(audio)
        total_duration += float(utterance.duration_seconds or 0.0)
        if total_duration >= target_duration:
            break

    if total_duration < target_duration:
        raise RuntimeError(f"Not enough audio for {speaker_id} {target_duration}s reference")

    ref_name = f"ref{int(target_duration)}s"
    speaker_root = REFS_ROOT / f"aishell3-{speaker_id}"
    speaker_transcripts_root = TRANSCRIPTS_ROOT / f"aishell3-{speaker_id}"
    speaker_root.mkdir(parents=True, exist_ok=True)
    speaker_transcripts_root.mkdir(parents=True, exist_ok=True)

    audio_path = speaker_root / f"{ref_name}.wav"
    text_path = speaker_root / f"{ref_name}.txt"
    transcript_path = speaker_transcripts_root / f"{ref_name}.txt"
    reference_text = " ".join(utterance.text for utterance in selected)

    sf.write(audio_path, concatenate_audio(audio_chunks), sample_rate)
    text_path.write_text(reference_text + "\n", encoding="utf-8")
    transcript_path.write_text(reference_text + "\n", encoding="utf-8")

    return {
        "case_id": f"aishell3-{speaker_id}-{ref_name}",
        "dataset": DATASET_REPO,
        "split": split,
        "speaker_id": speaker_id,
        "source_url": SOURCE_URL,
        "license": LICENSE,
        "audio": str(audio_path.relative_to(PROJECT_ROOT)),
        "text": str(text_path.relative_to(PROJECT_ROOT)),
        "transcript": str(transcript_path.relative_to(PROJECT_ROOT)),
        "duration_seconds": round(total_duration, 3),
        "sample_rate": int(sample_rate),
        "source_files": [
            {
                "wav_name": utterance.wav_name,
                "hf_path": utterance.hf_path,
                "duration_seconds": round(float(utterance.duration_seconds or 0.0), 3),
                "text": utterance.text,
            }
            for utterance in selected
        ],
    }


def concatenate_audio(chunks: list[object]) -> object:
    import numpy as np

    return np.concatenate(chunks)


def write_manifest(records: list[dict[str, object]], speaker_id: str, split: str) -> None:
    manifest_json = REPORTS_ROOT / "voice-cloning-materials.json"
    manifest_md = REPORTS_ROOT / "voice-cloning-materials.md"

    payload = {
        "dataset": DATASET_REPO,
        "dataset_revision": DATASET_REVISION,
        "split": split,
        "speaker_id": speaker_id,
        "source_url": SOURCE_URL,
        "license": LICENSE,
        "references": records,
        "target_texts": {
            case_id: str((TEXTS_ROOT / f"{case_id}.txt").relative_to(PROJECT_ROOT))
            for case_id in TARGET_TEXTS
        },
    }
    manifest_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Voice Cloning Materials",
        "",
        "## Source",
        "",
        f"- Dataset: `{DATASET_REPO}`",
        f"- Revision: `{DATASET_REVISION}`",
        f"- Split: `{split}`",
        f"- Speaker: `{speaker_id}`",
        f"- Source: {SOURCE_URL}",
        f"- License: {LICENSE}",
        "",
        "## Reference Audio",
        "",
    ]
    for record in records:
        lines.extend(
            [
                f"### {record['case_id']}",
                "",
                f"Audio: [{record['audio']}](../{Path(str(record['audio'])).relative_to('data')})",
                f"Text: [{record['text']}](../{Path(str(record['text'])).relative_to('data')})",
                f"Transcript: [{record['transcript']}](../{Path(str(record['transcript'])).relative_to('data')})",
                f"Duration: `{record['duration_seconds']}s`",
                "",
                "Source files:",
                "",
            ]
        )
        for source_file in record["source_files"]:
            lines.append(
                "- `{wav_name}` `{duration_seconds}s`: {text}".format(**source_file)
            )
        lines.append("")

    lines.extend(["## Target Texts", ""])
    for case_id, text in TARGET_TEXTS.items():
        path = TEXTS_ROOT / f"{case_id}.txt"
        lines.extend(
            [
                f"### {case_id}",
                "",
                f"File: [{path.relative_to(PROJECT_ROOT)}](../{path.relative_to(PROJECT_ROOT / 'data')})",
                "",
                "```text",
                text,
                "```",
                "",
            ]
        )

    lines.extend(
        [
            "## Notes",
            "",
            "- This manifest is manually readable but generated by `scripts/download_voice_cloning_materials.py`.",
            "- Copied WAV files and generated voice outputs remain ignored by git.",
            "- Keep upstream dataset license and source URL with every copied sample.",
        ]
    )
    manifest_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
