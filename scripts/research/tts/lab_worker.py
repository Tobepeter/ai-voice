"""看板「现场试」的常驻进程：从标准输入读一行 JSON 请求，往标准输出写一行 JSON 结果

由 showcase/server/tts-lab.ts（Vite 插件）在第一次用到时拉起，`pnpm dev` 退出时跟着退出，不用单独启动。
模型调用复用 mlx_run.py（Qwen3-TTS、VoxCPM2、OmniVoice，MLX 环境）；一次只放一个模型在内存里，
换模型先卸掉上一个。闲置 IDLE 秒（默认 10 分钟，环境变量 TTS_LAB_IDLE 可改）整个进程退出，连运行时的约 0.5 GB 一起还掉，
下次生成时插件再拉起，多等一两秒

请求：{"id": 1, "cmd": "generate", "model": "qwen3", "ref": 绝对路径, "ref_text": "...", "text": "...", "out": 绝对路径}
      {"id": 2, "cmd": "status"}
结果：{"id": 1, "ok": true, ...} 或 {"id": 1, "ok": false, "error": "..."}

单独调试：echo '{"id":1,"cmd":"status"}' | HF_HUB_OFFLINE=1 .temp/playground/mlx-stt/.venv/bin/python scripts/research/tts/lab_worker.py
"""
from __future__ import annotations

import gc
import json
import os
import select
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
IDLE = float(os.environ.get("TTS_LAB_IDLE", 600))

# 模型加载和生成会往标准输出打日志，协议只走原来的标准输出，其余都挪到标准错误
PROTOCOL = sys.stdout
sys.stdout = sys.stderr

state = dict(name=None, model=None, used=time.time())


def reply(message):
    PROTOCOL.write(json.dumps(message, ensure_ascii=False) + "\n")
    PROTOCOL.flush()


def unload():
    import mlx.core as mx

    state.update(name=None, model=None)
    gc.collect()
    mx.clear_cache()


def load(name):
    from mlx_audio.tts.utils import load_model
    from mlx_run import MODELS, snapshot

    if state["name"] == name:
        return 0.0
    unload()
    spec = MODELS[name]
    started = time.perf_counter()
    state.update(name=name, model=load_model(snapshot(spec["repo"], spec["revision"])))
    return time.perf_counter() - started


def generate(request):
    import mlx.core as mx
    import numpy as np
    from mlx_audio.audio_io import write
    from mlx_run import synthesize

    load_seconds = load(request["model"])
    model = state["model"]
    mx.reset_peak_memory()
    began = time.perf_counter()
    # 参考文字可以不给（页面上关掉开关）：各模型改走只用录音的克隆方式
    case = dict(text=request["text"], prompt=request["ref"], prompt_text=request.get("ref_text") or None)
    pieces = [np.array(result.audio) for result in synthesize(request["model"], model, "lab", case)]
    audio = np.concatenate(pieces) if pieces else np.zeros(0)
    seconds = time.perf_counter() - began
    Path(request["out"]).parent.mkdir(parents=True, exist_ok=True)
    write(request["out"], audio, model.sample_rate)
    duration = len(audio) / model.sample_rate
    return dict(load_seconds=round(load_seconds, 2), seconds=round(seconds, 2), audio_seconds=round(duration, 2),
                rtf=round(seconds / max(duration, 1e-6), 2), peak_gb=round(mx.get_peak_memory() / 1e9, 1))


def status():
    import mlx.core as mx

    return dict(model=state["name"], active_gb=round(mx.get_active_memory() / 1e9, 1), idle_seconds=round(time.time() - state["used"]))


def main():
    while True:
        ready, _, _ = select.select([sys.stdin], [], [], min(30, IDLE))
        if not ready:
            if time.time() - state["used"] > IDLE:
                return
            continue
        line = sys.stdin.readline()
        if not line:
            return
        request = json.loads(line)
        try:
            result = generate(request) if request["cmd"] == "generate" else status()
            reply(dict(id=request.get("id"), ok=True, **result))
        except Exception as error:
            reply(dict(id=request.get("id"), ok=False, error=f"{type(error).__name__}: {error}"[:500]))
        state["used"] = time.time()


if __name__ == "__main__":
    main()
