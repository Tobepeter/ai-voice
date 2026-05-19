#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
COSYVOICE_DIR = ROOT / "external" / "CosyVoice"
MODEL_DIR = "pretrained_models/CosyVoice2-0.5B"
OUTPUT_ROOT = ROOT / "data" / "outputs" / "cosyvoice-benchmark" / "aishell3-SSB0005"
REPORT_JSON = ROOT / "data" / "reports" / "voice-cloning" / "cosyvoice-benchmark.json"


@dataclass(frozen=True)
class Reference:
    ref_id: str
    wav: Path
    text: Path


@dataclass(frozen=True)
class Target:
    target_id: str
    text: Path


REFERENCES = [
    Reference(
        "ref10s",
        ROOT / "data" / "input" / "voice-cloning" / "refs" / "aishell3-SSB0005" / "ref10s.wav",
        ROOT / "data" / "input" / "voice-cloning" / "refs" / "aishell3-SSB0005" / "ref10s.txt",
    ),
    Reference(
        "ref27s",
        ROOT / "data" / "input" / "voice-cloning" / "refs" / "aishell3-SSB0005" / "ref27s.wav",
        ROOT / "data" / "input" / "voice-cloning" / "refs" / "aishell3-SSB0005" / "ref27s.txt",
    ),
]

TARGETS = [
    Target(
        "zh-basic",
        ROOT / "data" / "input" / "voice-cloning" / "texts" / "zh-basic.txt",
    ),
    Target(
        "zh-mixed",
        ROOT / "data" / "input" / "voice-cloning" / "texts" / "zh-mixed.txt",
    ),
]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def save_speech(path: Path, chunks: list[object], sample_rate: int) -> float:
    import torch
    import torchaudio

    path.parent.mkdir(parents=True, exist_ok=True)
    speech = torch.cat(chunks, dim=1) if len(chunks) > 1 else chunks[0]
    torchaudio.save(str(path), speech, sample_rate)
    return float(speech.shape[1] / sample_rate)


def generate(
    model: object,
    text: str,
    output_path: Path,
    *,
    prompt_text: str = "",
    prompt_wav: str = "",
    zero_shot_spk_id: str = "",
    text_frontend: bool = False,
) -> dict[str, object]:
    started_at = time.perf_counter()
    chunks = []
    for item in model.inference_zero_shot(
        text,
        prompt_text,
        prompt_wav,
        zero_shot_spk_id=zero_shot_spk_id,
        stream=False,
        text_frontend=text_frontend,
    ):
        chunks.append(item["tts_speech"].detach().cpu())
    duration_sec = save_speech(output_path, chunks, model.sample_rate)
    finished_at = time.perf_counter()
    generate_sec = finished_at - started_at
    return {
        "output": str(output_path.relative_to(ROOT)),
        "duration_sec": round(duration_sec, 3),
        "generate_sec": round(generate_sec, 3),
        "rtf": round(generate_sec / duration_sec, 3) if duration_sec else None,
        "chunks": len(chunks),
        "text_frontend": text_frontend,
    }


def main() -> int:
    sys.path.insert(0, str(COSYVOICE_DIR))
    sys.path.insert(0, str(COSYVOICE_DIR / "third_party" / "Matcha-TTS"))
    os.chdir(COSYVOICE_DIR)

    from cosyvoice.cli.cosyvoice import AutoModel

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)

    started_at = time.perf_counter()
    model = AutoModel(model_dir=MODEL_DIR, load_jit=False, load_trt=False, fp16=False)
    loaded_at = time.perf_counter()

    records: dict[str, object] = {
        "engine": "cosyvoice",
        "model_dir": MODEL_DIR,
        "model_load_sec": round(loaded_at - started_at, 3),
        "text_frontend": False,
        "direct": [],
        "register": [],
        "cached_batch": [],
    }

    direct_ref = REFERENCES[0]
    direct_target = TARGETS[0]
    direct_record = generate(
        model,
        read_text(direct_target.text),
        OUTPUT_ROOT / f"{direct_target.target_id}.{direct_ref.ref_id}.direct.wav",
        prompt_text=read_text(direct_ref.text),
        prompt_wav=str(direct_ref.wav),
        text_frontend=False,
    )
    direct_record.update(
        {
            "mode": "direct",
            "reference": direct_ref.ref_id,
            "reference_wav": str(direct_ref.wav.relative_to(ROOT)),
            "reference_text": str(direct_ref.text.relative_to(ROOT)),
            "target": direct_target.target_id,
            "target_text": str(direct_target.text.relative_to(ROOT)),
        }
    )
    records["direct"].append(direct_record)

    for reference in REFERENCES:
        spk_id = f"aishell3-SSB0005-{reference.ref_id}"
        register_started_at = time.perf_counter()
        ok = model.add_zero_shot_spk(read_text(reference.text), str(reference.wav), spk_id)
        register_finished_at = time.perf_counter()
        records["register"].append(
            {
                "reference": reference.ref_id,
                "spk_id": spk_id,
                "reference_wav": str(reference.wav.relative_to(ROOT)),
                "reference_text": str(reference.text.relative_to(ROOT)),
                "register_sec": round(register_finished_at - register_started_at, 3),
                "ok": bool(ok),
            }
        )

        for target in TARGETS:
            output_path = OUTPUT_ROOT / f"{target.target_id}.{reference.ref_id}.cached.wav"
            cached_record = generate(
                model,
                read_text(target.text),
                output_path,
                zero_shot_spk_id=spk_id,
                text_frontend=False,
            )
            cached_record.update(
                {
                    "mode": "cached",
                    "reference": reference.ref_id,
                    "spk_id": spk_id,
                    "reference_wav": str(reference.wav.relative_to(ROOT)),
                    "reference_text": str(reference.text.relative_to(ROOT)),
                    "target": target.target_id,
                    "target_text": str(target.text.relative_to(ROOT)),
                }
            )
            records["cached_batch"].append(cached_record)

    finished_at = time.perf_counter()
    records["total_sec"] = round(finished_at - started_at, 3)
    REPORT_JSON.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(records, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
