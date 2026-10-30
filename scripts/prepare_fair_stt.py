"""冻结带原音、参考文本和来源的多场景评测集"""
from __future__ import annotations

import hashlib
import io
import json
import random
import re
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path("data/input/fair-2026-10-30")
SEED = 20261030


def fetch(url, binary=False):
    cache = ROOT / "metadata" / (hashlib.sha256(url.encode()).hexdigest() + ".json")
    if not binary and cache.exists():
        return json.loads(cache.read_text())
    for attempt in range(8):
        try:
            with urllib.request.urlopen(url, timeout=45) as response:
                data = response.read()
            if not binary:
                cache.parent.mkdir(exist_ok=True)
                cache.write_bytes(data)
            return data if binary else json.loads(data)
        except Exception as error:
            if attempt == 7:
                raise
            print('retry', type(error).__name__, getattr(error, 'code', ''), flush=True)
            time.sleep(min(45, 5 * (attempt + 1)))


def rows(dataset, config, split, offset, length=1):
    time.sleep(1)
    query = urllib.parse.urlencode(dict(dataset=dataset, config=config, split=split,
                                       offset=offset, length=length))
    return fetch("https://datasets-server.huggingface.co/rows?" + query)["rows"]


def save(case_id, content, reference, source):
    audio, rate = sf.read(io.BytesIO(content), dtype="float32", always_2d=True)
    assert rate == 16000 and 0 < len(audio) / rate <= 30
    mono = audio.mean(axis=1)
    fmt = sf.info(io.BytesIO(content)).format.lower()
    original = ROOT / "original" / f"{case_id}.{fmt}"
    original.write_bytes(content)
    path = ROOT / "audio" / f"{case_id}.wav"
    sf.write(path, mono, rate, subtype="PCM_16")
    text = ROOT / "reference" / f"{case_id}.txt"
    text.write_text(reference + "\n")
    return dict(source, case_id=case_id, audio=str(path), original=str(original),
                reference=reference, reference_file=str(text), duration=len(mono) / rate,
                sha256=hashlib.sha256(content).hexdigest(),
                prepared_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                locally_human_verified=False)


def acquire(spec):
    key, dataset, config, split, entry = spec
    row = entry["row"]
    content = fetch(row["audio"][0]["src"], binary=True)
    ref = row.get("text", row.get("transcription", ""))
    if key == "aishell":
        ref = ref.replace(" ", "")
        speaker = re.search(r"S\d+", row["name"])[0]
    else:
        speaker = str(row.get("original_speaker_id", row.get("speaker_id")))
    result = save(f"{key}-{split}-{entry['row_idx']:05}", content, ref, dict(
        group={"aishell": "zh", "ascend": "mixed", "librispeech": "en"}[key],
        dataset=dataset, config=config, split=split, row_index=entry["row_idx"],
        speaker_id=speaker, session_id=row.get("session_id", row.get("chapter_id")),
        source_id=row.get("id", row.get("name")), source_url="https://huggingface.co/datasets/" + dataset,
        license={"aishell": "Apache-2.0", "ascend": "CC-BY-SA-4.0", "librispeech": "CC-BY-4.0"}[key],
    ))
    print(result["case_id"], round(result["duration"], 2), flush=True)
    return result


def main():
    for name in ["original", "audio", "reference"]:
        (ROOT / name).mkdir(parents=True, exist_ok=True)
    old = Path(".temp/tasks/ai-voice/files/stt-candidates")
    entries = json.loads((old / "manifest.json").read_text())["samples"]
    samples = []
    for row in entries:
        source = {k: row[k] for k in ["dataset", "config", "split", "row_index", "speaker_id",
                                      "session_id", "source_id", "source_url", "license"]}
        source["group"] = "zh" if row["case_id"].startswith("aishell") else "mixed"
        samples.append(save(row["case_id"], (old / row["audio"]).read_bytes(),
                            (old / row["transcript"]).read_text().strip(), source))
    specs = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        offsets = [200 + 350 * i for i in range(20)]
        for batch in pool.map(lambda offset: rows("TwinkStart/AISHELL-1", "default", "test", offset), offsets):
            specs.append(("aishell", "TwinkStart/AISHELL-1", "default", "test", batch[0]))
        batches = list(pool.map(lambda offset: rows("CAiRE/ASCEND", "main", "validation", offset, 100),
                               [0, 250, 500, 750, 1000]))
        mixed = [r for batch in batches for r in batch
                 if r["row"]["language"] == "mixed" and 3 <= r["row"]["duration"] <= 30]
        random.Random(SEED).shuffle(mixed)
        groups = defaultdict(list)
        for r in mixed:
            groups[r["row"]["original_speaker_id"]].append(r)
        picked = []
        while len(picked) < 20 and groups:
            for spk in list(groups):
                picked.append(groups[spk].pop())
                if not groups[spk]:
                    del groups[spk]
                if len(picked) == 20:
                    break
        assert len(picked) == 20
        specs.extend(("ascend", "CAiRE/ASCEND", "main", "validation", r) for r in picked)
        for batch in pool.map(lambda offset: rows("openslr/librispeech_asr", "clean", "test", offset),
                              [50 + 130 * i for i in range(20)]):
            specs.append(("librispeech", "openslr/librispeech_asr", "clean", "test", batch[0]))
        samples.extend(pool.map(acquire, specs))
    assert len(samples) == 100
    assert len({r["sha256"] for r in samples}) == 100
    for i, seconds in enumerate([3, 10, 25]):
        content = io.BytesIO()
        sf.write(content, np.zeros(seconds * 16000, dtype=np.float32), 16000, format="WAV", subtype="PCM_16")
        samples.append(save(f"silence-{seconds}s", content.getvalue(), "", dict(
            group="silence", dataset="generated-zero-signal", speaker_id=None, source_url=None,
            license="project-generated", synthetic=True)))
    random.Random(SEED).shuffle(samples)
    manifest = dict(seed=SEED, samples=samples, sampling="fixed coverage sample; no model-output selection",
                    sample_rate=16000, normalization="mono PCM16; no denoise, no VAD", date="2026-10-30")
    (ROOT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print('FROZEN', len(samples), sum(r['duration'] for r in samples), flush=True)


if __name__ == "__main__":
    main()
