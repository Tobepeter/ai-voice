"""TTS 横评：用 mlx-audio 在本机 MLX 上跑 configs/tts/cases.yaml，每条写一个 wav 和一行耗时

MLX 环境运行（模型要先下到 HF 缓存，这里只离线读）：
  HF_HUB_OFFLINE=1 .temp/playground/mlx-stt/.venv/bin/python scripts/research/tts/mlx_run.py qwen3
可选 qwen3、qwen3-design、omnivoice、voxcpm2；输出 data/outputs/tts-eval/<模型>/<组>/<id>.wav 和 runs.jsonl
后面再写组名就只跑这几组，结果合并进已有的 runs.jsonl（其他组的记录保留），例如：
  ... mlx_run.py qwen3 cv3-wild cv3-hard cv3-emotion cv3-cross-en
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import mlx.core as mx
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[3]
# 换一套物料：TTS_CASES 指配置、TTS_OUT 指输出目录（参考录音录多长那组实验用），这时默认跑配置里的全部组，写了组名就只跑这几组
CASES = ROOT / os.environ.get("TTS_CASES", "configs/tts/cases.yaml")
OUT = ROOT / os.environ.get("TTS_OUT", "data/outputs/tts-eval")
CLONE = ["seed-normal", "seed-tongue", "seed-repeat", "daily", "long"]
CV3 = ["cv3-wild", "cv3-hard", "cv3-emotion", "cv3-cross-en"]

# 每个模型：权重、跑哪些组、怎么调用
MODELS = {
    "qwen3": dict(repo="mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit", revision="e7dd058565", groups=CLONE + CV3),
    "qwen3-design": dict(repo="mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit", revision="f90d617701", groups=["design"]),
    "omnivoice": dict(repo="mlx-community/OmniVoice-bf16", revision="8fb0b754ca", groups=CLONE + CV3 + ["design"]),
    "voxcpm2": dict(repo="mlx-community/VoxCPM2-8bit", revision="d52725898a", groups=CLONE + CV3 + ["design"]),
}


def snapshot(repo, revision):
    """下载时固定了提交号，缓存里没有 main 指针；按提交号前缀找本地快照目录"""
    from huggingface_hub.constants import HF_HUB_CACHE
    folder = Path(HF_HUB_CACHE) / f"models--{repo.replace('/', '--')}" / "snapshots"
    found = [path for path in folder.glob(f"{revision}*") if path.is_dir()]
    if not found:
        raise FileNotFoundError(f"缓存里没有 {repo}@{revision}，先运行 scripts/research/tts/download.sh")
    return str(found[0])


def cases():
    conf = yaml.safe_load(CASES.read_text())
    root = ROOT / conf.get("seed_root", ".")
    for group in conf["groups"]:
        for case in group["cases"]:
            prompt = case.get("prompt") or group.get("prompt")
            if prompt:
                prompt = str(root / prompt) if prompt.startswith("prompt-wavs/") else str(ROOT / prompt)
            yield group["key"], dict(case, prompt=prompt, prompt_text=case.get("prompt_text") or group.get("prompt_text"))


def synthesize(name, model, group, case):
    text = case["text"]
    if name == "qwen3":
        return model.generate(text=text, ref_audio=case["prompt"], ref_text=case["prompt_text"])
    if name == "qwen3-design":
        return model.generate_voice_design(text=text, instruct=case["instruct"], language="Chinese")
    if name == "omnivoice":
        if group == "design":
            return model.generate(text=text, instruct=case["attrs"])
        return model.generate(text=text, ref_audio=case["prompt"], ref_text=case["prompt_text"])
    if name == "voxcpm2":
        if group == "design":
            return model.generate(text=text, instruct=case["instruct"])
        # 官方说的高保真克隆：参考录音同时当续写的开头，带上它的文字
        return model.generate(text=text, ref_audio=case["prompt"], prompt_audio=case["prompt"], prompt_text=case["prompt_text"])
    raise ValueError(name)


def main(name, *only):
    from mlx_audio.audio_io import write
    from mlx_audio.tts.utils import load_model

    spec = MODELS[name]
    started = time.perf_counter()
    model = load_model(snapshot(spec["repo"], spec["revision"]))
    load_seconds = time.perf_counter() - started
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    if "TTS_CASES" in os.environ:
        groups = [group["key"] for group in yaml.safe_load(CASES.read_text())["groups"] if not only or group["key"] in only]
    else:
        groups = [group for group in spec["groups"] if not only or group in only]
    path = folder / "runs.jsonl"
    kept = [line for line in path.read_text().splitlines() if line.strip() and json.loads(line)["group"] not in groups] if only and path.is_file() else []
    log = path.open("w")
    for line in kept:
        log.write(line + "\n")
    for group, case in cases():
        if group not in groups:
            continue
        target = folder / group / f"{case['id']}.wav"
        target.parent.mkdir(parents=True, exist_ok=True)
        mx.reset_peak_memory()
        began = time.perf_counter()
        try:
            pieces = [np.array(result.audio) for result in synthesize(name, model, group, case)]
            audio = np.concatenate(pieces) if pieces else np.zeros(0)
            rate = model.sample_rate
            write(str(target), audio, rate)
            seconds = time.perf_counter() - began
            row = dict(model=name, repo=spec["repo"], group=group, id=case["id"], audio=str(target.relative_to(ROOT)),
                       seconds=round(seconds, 3), audio_seconds=round(len(audio) / rate, 3), sample_rate=rate,
                       rtf=round(seconds / max(len(audio) / rate, 1e-6), 3), peak_gb=round(mx.get_peak_memory() / 1e9, 2))
        except Exception as error:
            row = dict(model=name, group=group, id=case["id"], error=f"{type(error).__name__}: {error}"[:500])
        row["load_seconds"] = round(load_seconds, 2)
        log.write(json.dumps(row, ensure_ascii=False) + "\n")
        log.flush()
        print(group, case["id"], row.get("rtf", row.get("error")), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
