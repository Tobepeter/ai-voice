#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
COSYVOICE_DIR = ROOT / "external" / "CosyVoice"
MODEL_DIR = "pretrained_models/Fun-CosyVoice3-0.5B"
PROMPT_WAV = ROOT / "data" / "input" / "voice-cloning" / "refs" / "user" / "tobe-voice.wav"
PROMPT_TEXT = ROOT / "data" / "input" / "voice-cloning" / "refs" / "user" / "tobe-voice.auto.txt"
TARGET_TEXT = ROOT / "data" / "input" / "voice-cloning" / "texts" / "streaming-long.txt"
OUTPUT_ROOT = ROOT / "data" / "outputs" / "cosyvoice3" / "user" / "streaming" / "long"
VALIDATION_ROOT = ROOT / "data" / "outputs" / "voice-cloning-validation" / "sensevoice" / "cosyvoice3" / "user-streaming"
PROMPT_PREFIX = "You are a helpful assistant.<|endofprompt|>"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def save_speech(path: Path, chunks: list[object], sample_rate: int) -> float:
    import torch
    import torchaudio

    path.parent.mkdir(parents=True, exist_ok=True)
    speech = torch.cat(chunks, dim=1) if len(chunks) > 1 else chunks[0]
    torchaudio.save(str(path), speech, sample_rate)
    return float(speech.shape[1] / sample_rate)


def generate_zero_shot(
    model: object,
    *,
    text: str,
    prompt_text: str,
    output_path: Path,
    stream: bool,
    keep_chunks: bool = False,
) -> dict[str, object]:
    import torchaudio

    chunks_dir = output_path.parent / "chunks"
    if keep_chunks:
        chunks_dir.mkdir(parents=True, exist_ok=True)
        for old_chunk in chunks_dir.glob("*.wav"):
            old_chunk.unlink()

    chunks = []
    timeline = []
    started_at = time.perf_counter()
    audio_cursor_sec = 0.0
    for index, item in enumerate(
        model.inference_zero_shot(
            text,
            prompt_text,
            str(PROMPT_WAV),
            stream=stream,
            speed=1.0,
            text_frontend=True,
        )
    ):
        arrived_at = time.perf_counter()
        speech = item["tts_speech"].detach().cpu()
        chunks.append(speech)
        duration_sec = float(speech.shape[1] / model.sample_rate)
        audio_start_sec = audio_cursor_sec
        audio_end_sec = audio_cursor_sec + duration_sec
        if keep_chunks:
            torchaudio.save(str(chunks_dir / f"{index:03d}.wav"), speech, model.sample_rate)
        timeline.append(
            {
                "index": index,
                "arrived_sec": round(arrived_at - started_at, 3),
                "duration_sec": round(duration_sec, 3),
                "audio_start_sec": round(audio_start_sec, 3),
                "audio_end_sec": round(audio_end_sec, 3),
            }
        )
        audio_cursor_sec = audio_end_sec

    if not chunks:
        raise RuntimeError("CosyVoice produced no audio chunks")

    finished_at = time.perf_counter()
    audio_duration_sec = save_speech(output_path, chunks, model.sample_rate)
    total_sec = finished_at - started_at
    first_chunk_sec = timeline[0]["arrived_sec"]
    chunk_intervals = [
        round(timeline[index]["arrived_sec"] - timeline[index - 1]["arrived_sec"], 3)
        for index in range(1, len(timeline))
    ]
    playback_underflows = []
    for chunk in timeline:
        needed_at_sec = first_chunk_sec + chunk["audio_start_sec"]
        underflow_sec = max(0.0, chunk["arrived_sec"] - needed_at_sec)
        playback_underflows.append(round(underflow_sec, 3))

    return {
        "output": str(output_path.relative_to(ROOT)),
        "stream": stream,
        "chunk_count": len(chunks),
        "first_chunk_sec": first_chunk_sec,
        "total_generate_sec": round(total_sec, 3),
        "audio_duration_sec": round(audio_duration_sec, 3),
        "rtf": round(total_sec / audio_duration_sec, 3) if audio_duration_sec else None,
        "chunk_intervals_sec": chunk_intervals,
        "max_playback_underflow_sec": max(playback_underflows) if playback_underflows else 0,
        "timeline": timeline,
    }


def transcribe_streamed_audio() -> Path:
    command = [
        "uv",
        "run",
        "ai-voice",
        "transcribe",
        str(OUTPUT_ROOT / "streamed.wav"),
        "--engine",
        "sensevoice",
        "--model",
        "iic/SenseVoiceSmall",
        "--device",
        "cpu",
        "--output-root",
        str(VALIDATION_ROOT.relative_to(ROOT)),
    ]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            "SenseVoice validation failed\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )
    generated = VALIDATION_ROOT / "sensevoice" / "small" / "streamed.txt"
    if not generated.exists():
        raise FileNotFoundError(f"Missing SenseVoice output: {generated}")
    local_copy = OUTPUT_ROOT / "sensevoice.txt"
    local_copy.write_text(read_text(generated) + "\n", encoding="utf-8")
    return local_copy


def main() -> int:
    sys.path.insert(0, str(COSYVOICE_DIR))
    sys.path.insert(0, str(COSYVOICE_DIR / "third_party" / "Matcha-TTS"))
    os.chdir(COSYVOICE_DIR)

    from cosyvoice.cli.cosyvoice import AutoModel

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    text = read_text(TARGET_TEXT)
    prompt_text = PROMPT_PREFIX + read_text(PROMPT_TEXT)

    load_started_at = time.perf_counter()
    model = AutoModel(model_dir=MODEL_DIR, load_trt=False, fp16=False)
    loaded_at = time.perf_counter()

    direct = generate_zero_shot(
        model,
        text=text,
        prompt_text=prompt_text,
        output_path=OUTPUT_ROOT / "direct.wav",
        stream=False,
    )
    streamed = generate_zero_shot(
        model,
        text=text,
        prompt_text=prompt_text,
        output_path=OUTPUT_ROOT / "streamed.wav",
        stream=True,
        keep_chunks=True,
    )
    sensevoice = transcribe_streamed_audio()

    payload = {
        "engine": "cosyvoice3",
        "model_dir": MODEL_DIR,
        "prompt_wav": str(PROMPT_WAV.relative_to(ROOT)),
        "prompt_text": str(PROMPT_TEXT.relative_to(ROOT)),
        "target_text": str(TARGET_TEXT.relative_to(ROOT)),
        "output_root": str(OUTPUT_ROOT.relative_to(ROOT)),
        "sample_rate": model.sample_rate,
        "model_load_sec": round(loaded_at - load_started_at, 3),
        "direct": direct,
        "streamed": streamed,
        "sensevoice": str(sensevoice.relative_to(ROOT)),
        "streaming_start_advantage_sec": round(direct["total_generate_sec"] - streamed["first_chunk_sec"], 3),
    }
    (OUTPUT_ROOT / "timeline.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
