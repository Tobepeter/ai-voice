"""模型子进程：使用已准备的环境，禁止网络访问"""
from __future__ import annotations

import contextlib
import json
import os
import sys
import time


def main(name):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    # No backend may silently download missing resources.
    def offline(event, args):
        if event in ("socket.connect", "socket.getaddrinfo"):
            raise RuntimeError("离线运行：缺少模型或本地依赖，请自行准备")
    sys.addaudithook(offline)
    from ai_voice.web.worker import Worker
    worker = Worker(name, local_only=True)
    ready = False
    for line in sys.stdin:
        try:
            request = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                action = request["action"]
                if action == "prepare":
                    result = worker.prepare(request["audio"])
                elif action == "warmup" and ready:
                    result = dict(already_ready=True, load_seconds=0, seconds=0)
                elif action == "warmup":
                    result = worker.recognize(request["audio"], [[0, request["frames"]]])
                    ready = True
                    result.pop("text", None)
                    result.pop("segments", None)
                    result["already_ready"] = False
                else:
                    result = worker.recognize(request["audio"], request["bounds"], request.get("hotwords"))
                    if not result.get("skipped"):
                        ready = True
                    started = time.perf_counter()
                    if not request.get("raw"):
                        from opencc import OpenCC
                        result["text_raw"] = result["text"]
                        result["text"] = OpenCC("t2s").convert(result["text"])
                    result["simplification_seconds"] = time.perf_counter() - started
            response = dict(ok=True, result=result)
        except Exception as error:
            response = dict(ok=False, error=f"{type(error).__name__}: {error}")
        print(json.dumps(response, ensure_ascii=False), flush=True)
