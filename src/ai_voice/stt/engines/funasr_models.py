from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path
from typing import Any

from ai_voice.stt.schemas import Segment, Transcript

PROFILES = {
    "paraformer-zh": {
        "engine": "paraformer",
        "repo": "funasr/paraformer-zh",
        "revision": "d7811ee3ac581fbcfdeb37c98c6ba674028433dc",
        "hub": "hf",
        "files": ["model.pt", "config.yaml", "configuration.json", "am.mvn", "seg_dict", "tokens.json"],
    },
    "fun-asr-nano-2512": {
        "engine": "fun-asr-nano",
        "repo": "FunAudioLLM/Fun-ASR-Nano-2512",
        "revision": "db823224e5c2510001b4a3d3ed97f430bd52ac88",
        "hub": "ms",
        "revision_kind": "weight_file_commit",
        "weight_sha256": "81fec8616083c69377f3ceef36aba3655660ee0ca69a5d4a1e9810cd340ca499",
    },
}


def load_model(model_name: str, device: str = "cpu", local_only: bool = False) -> Any:
    from funasr import AutoModel

    if model_name not in PROFILES:
        raise ValueError(f"Supported models: {', '.join(PROFILES)}")
    if device not in ("cpu", "auto"):
        raise ValueError("These first-run profiles currently support CPU only")
    profile = PROFILES[model_name]
    if profile["hub"] == "hf":
        from huggingface_hub import snapshot_download
        from huggingface_hub.errors import LocalEntryNotFoundError

        try:
            # 只下了需要的文件；新版 huggingface_hub 离线读取时会检查快照完整，所以只按这几个文件查
            path = Path(snapshot_download(profile["repo"], revision=profile["revision"], allow_patterns=profile["files"], local_files_only=True))
        except LocalEntryNotFoundError:
            path = None
        if path is None or not all((path / name).is_file() for name in profile["files"]):
            if local_only:
                raise FileNotFoundError(f"缺少本地模型：{profile['repo']}")
            path = Path(snapshot_download(profile["repo"], revision=profile["revision"], allow_patterns=profile["files"]))
    else:
        from modelscope import snapshot_download

        # ModelScope uses branch/tag revisions; pin the actual weight by SHA256.
        try:
            path = Path(snapshot_download(profile["repo"], local_files_only=True))
            required = ["model.pt", "configuration.json", "config.yaml", "multilingual.tiktoken"]
            required += [f"Qwen3-0.6B/{name}" for name in (
                "tokenizer.json", "config.json", "tokenizer_config.json",
                "generation_config.json", "merges.txt", "vocab.json",
            )]
            if not all((path / name).is_file() for name in required):
                raise FileNotFoundError("Incomplete Nano cache")
        except (ValueError, FileNotFoundError):
            if local_only:
                raise FileNotFoundError(f"缺少或不完整的本地模型：{profile['repo']}") from None
            path = Path(snapshot_download(
                profile["repo"], revision="master",
                ignore_file_pattern=["example/*", "images/*", "README*"],
            ))
        with (path / "model.pt").open("rb") as weight:
            if hashlib.file_digest(weight, "sha256").hexdigest() != profile["weight_sha256"]:
                raise ValueError("Nano checkpoint changed; review the pinned profile before using it")
    kwargs = {}
    if model_name == "fun-asr-nano-2512":
        kwargs["llm_conf"] = {"llm_dtype": "fp32"}
    model = AutoModel(
        model=str(path), hub=profile["hub"], device="cpu", ncpu=4,
        disable_update=True, disable_pbar=True, disable_log=True,
        trust_remote_code=False, **kwargs,
    )
    model.ai_voice_profile = profile
    return model


def transcribe_with_model(source: Path, model: Any, model_name: str) -> Transcript:
    import soundfile as sf

    profile = PROFILES[model_name]
    info = sf.info(source)
    if info.samplerate != 16000 or info.frames == 0 or info.duration > 30:
        raise ValueError("First-run inputs must be nonempty 16 kHz audio <= 30 s; resample/segment first")
    samples, _ = sf.read(source, dtype="float32", always_2d=True)
    samples = samples.mean(axis=1)
    kwargs = {"output_timestamp": True, "disable_pbar": True}
    if model_name == "fun-asr-nano-2512":
        import torch

        samples = torch.from_numpy(samples)
        kwargs.update(itn=True, hotwords=[], llm_dtype="fp32", max_length=256)
    started = time.perf_counter()
    results = model.generate(input=samples, cache={}, batch_size=1, **kwargs)
    elapsed = time.perf_counter() - started
    raw = results[0] if results else {}
    text = raw.get("text", "").strip()
    if model_name == "paraformer-zh":
        text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    return Transcript(
        engine=profile["engine"], model=model_name, source=str(source), text=text,
        segments=[Segment(start=0, end=info.duration, text=text)] if text else [],
        duration=info.duration, elapsed_seconds=elapsed,
        metadata={
            "model_repo": profile["repo"], "model_revision": profile["revision"],
            "revision_kind": profile.get("revision_kind", "repository_commit"),
            "weight_sha256": profile.get("weight_sha256"),
            "hub": profile["hub"], "provider": "cpu", "num_threads": 4,
            "dtype": str(next(model.model.parameters()).dtype),
            "vad": False, "segmentation": "whole_clip",
            "timestamp_requested": True, "raw_result": raw,
        },
    )
