"""TTS 横评：IndexTTS 2.5 的 MLX 版（vanch007/mlx-indextts2）跑 configs/tts/cases.yaml，输出格式和 mlx_run.py 一样

用它自己的环境运行（源码和环境在 external/mlx-indextts2，见 external/README.md）：
  HF_HUB_OFFLINE=1 external/mlx-indextts2/.venv/bin/python scripts/research/tts/indextts_run.py [indextts | indextts-fp16]
权重从 HF 全局缓存读，不放进它默认的 models/ 目录；还要 facebook/w2v-bert-2.0 和 funasr/campplus 两个辅助模型。
8bit 版实测会偶发生成几乎无声的音频（同一句重跑一次好一次坏），所以另测 fp16 版对照。
它克隆时不用参考录音的文字；没有声音设计，跳过 design 组；情绪组按名字给情绪
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).parent))
from mlx_run import CLONE, OUT, cases, snapshot  # noqa: E402

VARIANTS = {
    "indextts": ("vanch007/mlx-indextts2-2.5-8bit", "3170ceff80"),
    "indextts-fp16": ("mlx-community/IndexTTS-2.5-fp16", "65644cd70d"),
}
GROUPS = CLONE + ["emotion"]


def main(name="indextts"):
    repo, revision = VARIANTS[name]
    import mlx.core as mx
    import soundfile as sf
    from mlx_indextts import IndexTTSv25

    started = time.perf_counter()
    model = IndexTTSv25(snapshot(repo, revision))
    load_seconds = time.perf_counter() - started
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    log = (folder / "runs.jsonl").open("w")
    for group, case in cases():
        if group not in GROUPS:
            continue
        target = folder / group / f"{case['id']}.wav"
        target.parent.mkdir(parents=True, exist_ok=True)
        options = dict(language="en" if case["id"] == "en" else "zh")
        if case.get("emotion"):
            options.update(emotion=case["emotion"], emo_alpha=0.8)
        mx.reset_peak_memory()
        began = time.perf_counter()
        try:
            model.generate(text=case["text"], reference_audio=case["prompt"], output_path=str(target), **options)
            seconds = time.perf_counter() - began
            info = sf.info(str(target))
            row = dict(model=name, repo=repo, group=group, id=case["id"], audio=str(target.relative_to(ROOT)),
                       seconds=round(seconds, 3), audio_seconds=round(info.duration, 3), sample_rate=info.samplerate,
                       rtf=round(seconds / max(info.duration, 1e-6), 3), peak_gb=round(mx.get_peak_memory() / 1e9, 2))
        except Exception as error:
            row = dict(model=name, group=group, id=case["id"], error=f"{type(error).__name__}: {error}"[:500])
        row["load_seconds"] = round(load_seconds, 2)
        log.write(json.dumps(row, ensure_ascii=False) + "\n")
        log.flush()
        print(group, case["id"], row.get("rtf", row.get("error")), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
