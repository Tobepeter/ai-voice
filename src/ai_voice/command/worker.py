"""模型子进程：使用已准备的环境，禁止网络访问"""
from __future__ import annotations

import contextlib
import json
import os
import sys
import time

from .performance import measure


@contextlib.contextmanager
def quiet_output(enabled):
    """上下文请求屏蔽第三方 stdout/stderr，含原生库写入"""
    if not enabled:
        yield
        return
    sys.stdout.flush()
    sys.stderr.flush()
    with open(os.devnull, 'w') as sink:
        saved = [os.dup(fd) for fd in (1, 2)]
        try:
            for fd in (1, 2):
                os.dup2(sink.fileno(), fd)
            yield
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            for fd, original in zip((1, 2), saved):
                os.dup2(original, fd)
                os.close(original)


def tidy_loop():
    """整理子进程：只处理文字，不碰音频"""
    from .postprocess import Tidy
    tidy = Tidy()
    for line in sys.stdin:
        response = {}
        try:
            request = json.loads(line)
            with measure(request, response) as options, contextlib.redirect_stdout(sys.stderr):
                if request["action"] == "warmup":
                    result = tidy.warmup(request.get("variant", "lora"))
                elif request["action"] == "screen_fix":
                    result = tidy.screen_fix(request["text"], request["screen"], request.get("variant", "lora"))
                else:
                    result = tidy.tidy(request["text"], request.get("variant", "lora"), **options)
            response.update(ok=True, result=result)
        except Exception as error:
            response.update(ok=False, error=f"整理失败（{type(error).__name__}）")
        print(json.dumps(response, ensure_ascii=False), flush=True)
        tidy.settle()


def main(name):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    # No backend may silently download missing resources.
    def offline(event, args):
        if event in ("socket.connect", "socket.getaddrinfo"):
            raise RuntimeError("离线运行：缺少模型或本地依赖，请自行准备")
    sys.addaudithook(offline)
    if name == "tidy":
        tidy_loop()
        return
    from ai_voice.web.worker import Worker
    worker = Worker(name, local_only=True)
    ready = False
    for line in sys.stdin:
        request = None
        response = {}
        try:
            request = json.loads(line)
            with measure(request, response) as options, quiet_output(bool(request.get('system_prompt'))), \
                    contextlib.redirect_stdout(sys.stderr):
                action = request["action"]
                if action == "prepare":
                    result = worker.prepare(request["audio"], request.get("start", 0), request.get("final", True))
                elif action == "warmup" and ready:
                    result = dict(already_ready=True, load_seconds=0, seconds=0)
                elif action == "warmup":
                    result = worker.recognize(request["audio"], [[0, request["frames"]]])
                    ready = True
                    result.pop("text", None)
                    result.pop("segments", None)
                    result["already_ready"] = False
                else:
                    result = worker.recognize(request["audio"], request["bounds"], request.get("hotwords"),
                                              request.get('system_prompt'), hotword_mode="bias", **options)
                    if not result.get("skipped"):
                        ready = True
                    started = time.perf_counter()
                    if not request.get("raw"):
                        from opencc import OpenCC
                        result["text_raw"] = result["text"]
                        result["text"] = OpenCC("t2s").convert(result["text"])
                    result["simplification_seconds"] = time.perf_counter() - started
            response.update(ok=True, result=result)
        except Exception as error:
            private = isinstance(request, dict) and request.get('system_prompt')
            message = ('带提示词的转写失败；异常详情已隐藏，请检查环境或尝试不带提示词转写'
                       if private else f"识别失败（{type(error).__name__}）")
            response.update(ok=False, error=message)
        finally:
            request = None
            line = None
        print(json.dumps(response, ensure_ascii=False), flush=True)
