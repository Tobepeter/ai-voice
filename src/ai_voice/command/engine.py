from __future__ import annotations

import importlib.resources
import json
import os
import select
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

from .runtime import Failure, MAX_MESSAGE, config, encode, paths
from .prompts import compose_prompt, usage, validate_context, validate_system_prompt


class Engines:
    def __init__(self):
        self.workers = {}
        self.ready = set()
        self.progress = lambda stage: None

    def loaded(self):
        return sorted(name for name, process in list(self.workers.items())
                      if name in self.ready and process.poll() is None)

    def discard(self, name):
        if name not in self.workers:
            return
        process = self.workers.pop(name)
        process.kill()
        process.wait(timeout=5)
        for pipe in (process.stdin, process.stdout):
            try:
                pipe.close()
            except OSError:
                pass
        self.ready.discard(name)

    def close(self):
        for name in list(self.workers):
            self.discard(name)

    def call(self, name, payload, deadline):
        data = encode(payload)
        if len(data) > MAX_MESSAGE:
            raise Failure("模型请求过大")
        if name not in self.workers:
            python = config()["mlx_python" if name in ("qwen", "tidy") else "python"]
            if not Path(python).is_file():
                raise Failure(f"缺少 Python 环境：{python}")
            env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
            env.pop("PYTHONPATH", None)
            # Worker stderr follows the daemon log, never the CLI text output.
            self.workers[name] = subprocess.Popen(
                [python, str(Path(sys.argv[0]).resolve()), "_worker", name],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=None, env=env,
                cwd=paths()[1], bufsize=0,
            )
        process = self.workers[name]
        try:
            # Nonblocking writes share the response deadline and retry partial writes.
            fd = process.stdin.fileno()
            os.set_blocking(fd, False)
            pending = memoryview(data)
            while pending:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([], [fd], [], remaining)[1]:
                    raise Failure("发送模型请求超时，模型进程已回收", 4)
                try:
                    written = os.write(fd, pending[:65536])
                except BlockingIOError:
                    continue
                if written <= 0:
                    raise Failure("模型请求管道已关闭")
                pending = pending[written:]
            result = bytearray()
            while b"\n" not in result:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
                    raise Failure("识别/预热超时，模型进程已回收", 4)
                part = os.read(process.stdout.fileno(), 65536)
                if not part:
                    raise Failure(f"{name} 进程退出；请检查依赖，见 {paths()[1] / 'daemon.log'}")
                result.extend(part)
                if len(result) > MAX_MESSAGE:
                    raise Failure("模型响应过大")
            response = json.loads(result.split(b"\n", 1)[0])
            if not response["ok"]:
                raise Failure(response["error"])
            if payload["action"] != "prepare" and not response["result"].get("skipped"):
                self.ready.add(name)
            return response["result"]
        except Exception:
            self.discard(name)
            raise

    def tidy(self, text, variant, deadline, context=None):
        """有屏幕文字时先做屏幕纠错再整理；纠错结果放进 screen_fix，不含屏幕原文"""
        fixed = None
        if context:
            self.progress("screen_fix")
            fixed = self.call("tidy", dict(action="screen_fix", text=text, screen=context["text"], variant=variant), deadline)
            text = fixed.pop("text")
        self.progress("tidy")
        result = self.call("tidy", dict(action="tidy", text=text, variant=variant), deadline)
        if fixed is not None:
            result["screen_fix"] = fixed
        return result

    def execute(self, payload, deadline):
        variant = payload.get("tidy_model", "lora")
        if payload.get("action") == "tidy":
            started = time.perf_counter()
            context = validate_context(payload["context"])[0] if payload.get("context") is not None else None
            result = self.tidy(payload.get("text", ""), variant, deadline, context)
            result["server_seconds"] = time.perf_counter() - started
            return result
        model = payload.get("model")
        if model not in ("qwen", "nano", "sherpa"):
            raise Failure("未知模型")
        system_prompt = payload.get("system_prompt")
        validate_system_prompt(system_prompt, model)
        if model != 'qwen' and (payload.get('context_requested') or payload.get('context') is not None):
            raise Failure("--context-stdin 当前仅支持 qwen", 2)
        context, reason = None, payload.get("context_reason")
        if reason not in (None, 'empty', 'invalid', 'unsupported', 'unavailable'):
            reason = 'invalid'
        if payload.get("context") is not None:
            context, reason = validate_context(payload["context"])
        prompt = compose_prompt(system_prompt, context)
        started = time.perf_counter()
        # Private scratch is separate from the application-managed temp directory.
        with tempfile.TemporaryDirectory(prefix="job-", dir=paths()[1]) as folder:
            wav = Path(folder) / "audio.wav"
            if payload["action"] == "warmup":
                wav.write_bytes(importlib.resources.files("ai_voice.command").joinpath("warmup.wav").read_bytes())
                with wave.open(str(wav)) as audio:
                    frames = audio.getnframes()
                # Preheat shared VAD too; it is needed even for a Qwen-only request.
                self.progress("vad")
                prepared = self.call("nano", dict(action="prepare", audio=str(wav)), deadline)
                self.progress("model_warmup")
                result = self.call(model, dict(action="warmup", audio=str(wav), frames=frames), deadline)
            else:
                source = Path(payload["audio"])
                if not source.is_absolute() or not source.is_file():
                    raise Failure(f"音频文件不存在或不是绝对路径：{source}")
                self.progress("decoding")
                stream = payload.get("stream")
                # 边录边写的 WAV 文件头里还没回填长度，按文件实际大小读
                header = ["-f", "wav", "-ignore_length", "1"] if stream else []
                try:
                    subprocess.run(
                        [config()["ffmpeg"], "-v", "error", "-nostdin", "-y", *header, "-i", str(source),
                         "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)],
                        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                        timeout=max(0.01, min(120, deadline - time.monotonic())),
                    )
                except subprocess.CalledProcessError as error:
                    raise Failure(f"音频解码失败：{error.stderr.decode(errors='replace')[-1000:]}") from None
                except subprocess.TimeoutExpired:
                    raise Failure("音频解码超时", 4) from None
                decode_seconds = time.perf_counter() - started
                self.progress("vad")
                prepared = self.call("nano", dict(action="prepare", audio=str(wav), **(stream or {})), deadline)
                self.progress("model_inference")
                result = self.call(model, dict(action="recognize", audio=str(wav), bounds=prepared["bounds"],
                    hotwords=payload.get("hotwords", []), raw=payload.get("raw", False), system_prompt=prompt), deadline)
                consumed = result.pop('prompt_used', False)
                if payload.get('context_requested'):
                    result['context'] = usage(bool(context), consumed, reason)
                if system_prompt is not None:
                    result['system_prompt'] = usage(bool(system_prompt.strip()), consumed,
                                                   'empty' if not system_prompt.strip() else None)
                result["decode_seconds"] = decode_seconds
                if stream:
                    result.update(done_until=prepared["done_until"], duration=prepared["duration"], final=stream["final"])
            if payload.get("tidy"):
                if payload["action"] == "warmup":
                    self.progress("tidy_warmup")
                    result["tidy"] = self.call("tidy", dict(action="warmup", variant=variant), deadline)
                else:
                    tidied = self.tidy(result["text"], variant, deadline, context)
                    result["text_asr"] = result["text"]
                    result["text"] = tidied.pop("text")
                    if "screen_fix" in tidied:
                        result["screen_fix"] = tidied.pop("screen_fix")
                    result["tidy"] = tidied
            result.update(model=model, preparation=prepared, server_seconds=time.perf_counter() - started)
            return result
