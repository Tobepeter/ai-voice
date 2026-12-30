"""Qwen3-ASR 0.6B 和 1.7B 对比：固定集 + 本机真人录音，结果写到 data/outputs/qwen-size/（不进 Git）

用 MLX 环境从项目根运行：PYTHONPATH=src .temp/playground/mlx-stt/.venv/bin/python scripts/research/stt/qwen-size.py --recordings 录音目录 --hotwords 词表.txt
- 固定集：整条识别、不带热词，和 data/outputs/priority-stt/qwen.json 的跑法一样，可以和看板上其他模型放一起比
- 真人录音：走 stt 的切段和热词加分，带热词、不带热词各一遍
两个模型放在同一个进程里逐条交替跑，机器忙闲对两边影响一样
"""
import argparse
import json
import os
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
import mlx.core as mx
import soundfile as sf
from huggingface_hub import snapshot_download
from mlx_audio.stt import load
from opencc import OpenCC

from ai_voice import catalog
from ai_voice.web.worker import Worker

# 0.6B 用 stt 正在用的那份，1.7B 用 Hugging Face 缓存
MODELS = {"0.6B": lambda: catalog.locate("qwen")[1],
          "1.7B": lambda: snapshot_download("mlx-community/Qwen3-ASR-1.7B-8bit", local_files_only=True)}
OUT = Path("data/outputs/qwen-size")
simple = OpenCC("t2s").convert


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--recordings", type=Path)
    parser.add_argument("--hotwords", type=Path)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    words = [w.strip() for w in args.hotwords.read_text().splitlines() if w.strip()] if args.hotwords else []

    workers, info = {}, {}
    for name, locate in MODELS.items():
        before, started = mx.get_active_memory(), time.perf_counter()
        workers[name] = Worker("qwen", local_only=True)
        workers[name].model = load(str(locate()))
        mx.eval(workers[name].model.parameters())
        info[name] = dict(load_seconds=time.perf_counter() - started, weights_gib=(mx.get_active_memory() - before) / 1024**3)

    def peak(name, run):
        """单个模型这一步比另一个模型的权重多用了多少，取最大值"""
        other = sum(info[k]["weights_gib"] for k in info if k != name)
        mx.reset_peak_memory()
        started = time.perf_counter()
        result = run()
        mx.synchronize()
        seconds = time.perf_counter() - started
        info[name]["peak_gib"] = max(info[name].get("peak_gib", 0), mx.get_peak_memory() / 1024**3 - other)
        return result, seconds

    warm = sf.read("data/input/zh-clean-001.wav", dtype="float32")[0]
    for worker in workers.values():
        worker.model.generate(warm, max_tokens=256, temperature=0)

    fixed = []
    for case in json.loads(Path("data/input/fair-stt/manifest.json").read_text())["samples"]:
        audio = sf.read(case["audio"], dtype="float32")[0]
        for name, worker in workers.items():
            result, seconds = peak(name, lambda: worker.model.generate(audio, max_tokens=256, temperature=0).text)
            fixed.append(dict(model=name, case_id=case["case_id"], text=result, seconds=seconds, audio_seconds=case["duration"]))

    recordings = []
    for path in sorted(args.recordings.glob("*.wav")) if args.recordings else []:
        bounds = workers["0.6B"].prepare(str(path))
        row = dict(id=path.stem, audio=str(path), seconds=bounds["duration"], results={})
        for name, worker in workers.items():
            for key, hotwords in (("hot", words), ("plain", [])):
                result, seconds = peak(name, lambda: worker.recognize(str(path), bounds["bounds"], hotwords, hotword_mode="bias"))
                row["results"][f"{name}/{key}"] = dict(text=simple(result["text"]), seconds=seconds,
                                                       written=(result.get("hotwords") or {}).get("written", []),
                                                       fallback=(result.get("hotwords") or {}).get("fallback_segments", []))
        recordings.append(row)

    (OUT / "result.json").write_text(json.dumps(dict(models=info, hotwords=words, fixed=fixed, recordings=recordings), ensure_ascii=False, indent=1))
    print(json.dumps(info, ensure_ascii=False))
    print("固定集", len(fixed) // 2, "条，录音", len(recordings), "条，热词", len(words), "个")


if __name__ == "__main__":
    main()
