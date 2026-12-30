"""Qwen3-ASR 0.6B 和 1.7B 对比：公开固定集，结果写到 data/outputs/qwen-size/（不进 Git），看板「语音识别」逐条听也读它

用 MLX 环境从项目根运行：PYTHONPATH=src .temp/playground/mlx-stt/.venv/bin/python scripts/research/stt/qwen-size.py
整条识别、不带热词，和 data/outputs/priority-stt/qwen.json 的跑法一样，可以和其他模型放一起比
两个模型放在同一个进程里逐条交替跑，机器忙闲对两边影响一样
"""
import json
import os
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
import mlx.core as mx
import soundfile as sf
from huggingface_hub import snapshot_download
from mlx_audio.stt import load

# 都用 Hugging Face 缓存；测的时候 stt 用的是 0.6B，后来换成了 1.7B
MODELS = {"0.6B": lambda: snapshot_download("mlx-community/Qwen3-ASR-0.6B-8bit", local_files_only=True),
          "1.7B": lambda: snapshot_download("mlx-community/Qwen3-ASR-1.7B-8bit", local_files_only=True)}
OUT = Path("data/outputs/qwen-size")


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    loaded, info = {}, {}
    for name, locate in MODELS.items():
        before, started = mx.get_active_memory(), time.perf_counter()
        loaded[name] = load(str(locate()))
        mx.eval(loaded[name].parameters())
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
    for model in loaded.values():
        model.generate(warm, max_tokens=256, temperature=0)

    fixed = []
    for case in json.loads(Path("data/input/fair-stt/manifest.json").read_text())["samples"]:
        audio = sf.read(case["audio"], dtype="float32")[0]
        for name, model in loaded.items():
            result, seconds = peak(name, lambda: model.generate(audio, max_tokens=256, temperature=0).text)
            fixed.append(dict(model=name, case_id=case["case_id"], text=result, seconds=seconds, audio_seconds=case["duration"]))

    (OUT / "result.json").write_text(json.dumps(dict(models=info, fixed=fixed), ensure_ascii=False, indent=1))
    print(json.dumps(info, ensure_ascii=False))
    print("固定集", len(fixed) // 2, "条")


if __name__ == "__main__":
    main()
