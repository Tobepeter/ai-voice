from __future__ import annotations

import importlib.resources
import json
import os
import select
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

from .runtime import Failure, MAX_MESSAGE, encode, ffmpeg, launcher, paths, require_model, targets
from .prompts import compose_prompt, usage, validate_context, validate_system_prompt

MAX_DOWNLOAD = 200 * 1024 * 1024
# HTTP 传来的音频只放行常见格式，不让 FFmpeg 按播放列表去读别的文件
AUDIO_FORMATS = "wav,mp3,mov,flac,ogg,aac"


def fetch(url, target, deadline):
    """把 URL 的音频下载到任务目录；不走代理，localhost 也能下"""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    size = 0
    try:
        with opener.open(url, timeout=max(0.01, min(60, deadline - time.monotonic()))) as response, target.open("wb") as out:
            while part := response.read(1 << 20):
                size += len(part)
                if size > MAX_DOWNLOAD:
                    raise Failure(f"音频超过 {MAX_DOWNLOAD // 1024 ** 2} MB", 2)
                out.write(part)
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise Failure(f"下载音频失败：{error}", 2) from None


def finish_rules(result, payload):
    """把规则层套在结果的 text 上；原文另存，方便对照"""
    if payload.get("rules") is None:
        return
    from .postprocess import apply_rules
    before = result["text"]
    result["text"], result["rules"] = apply_rules(before, payload.get("hotwords", []), payload["rules"], payload.get("rules_config"))
    result.setdefault("text_asr" if payload["action"] == "transcribe" else "text_input", before)


def check_model(model):
    if model not in ("qwen", "nano", "sherpa"):
        raise Failure("未知模型", 2)


class Engines:
    def __init__(self):
        self.workers = {}
        self.diagnostics = None
        self.ready = set()
        self.progress = lambda stage: None
        self.measure = lambda seconds: None

    def loaded(self):
        return sorted(name for name, process in list(self.workers.items())
                      if name in self.ready and process.poll() is None)

    def detach(self, groups):
        """把这几组的模型进程摘下来交给 reap 结束；摘的时候要占着 busy，结束可以放到外面，不挡新请求"""
        names = [name for name in self.workers if ("tidy" if name == "tidy" else "asr") in groups]
        self.ready.difference_update(names)
        return {name: self.workers.pop(name) for name in names}

    def discard(self, name):
        if name in self.workers:
            self.ready.discard(name)
            self.reap(self.workers.pop(name))

    @staticmethod
    def reap(process):
        process.kill()
        process.wait(timeout=5)
        for pipe in (process.stdin, process.stdout):
            try:
                pipe.close()
            except OSError:
                pass

    def close(self):
        for name in list(self.workers):
            self.discard(name)

    def call(self, name, payload, deadline):
        entry = None
        if self.diagnostics is not None:
            started = time.perf_counter()
            entry = dict(action=payload["action"], worker=name, reused=name in self.workers)
            self.diagnostics["calls"].append(entry)
            payload = dict(payload, verbose=True)
        data = encode(payload)
        if entry is not None:
            entry.update(request_bytes=len(data), encode_seconds=time.perf_counter() - started)
        if len(data) > MAX_MESSAGE:
            raise Failure("模型请求过大")
        if name not in self.workers:
            command = launcher(name)
            env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
            env.pop("PYTHONPATH", None)
            if name == "tidy" and env.get("STT_TIDY_WIRED") != "0":
                # GPU 闲 2 秒左右，macOS 就会放掉锁住的内存，要 MLX 定时续锁，见 postprocess.py 的 hold
                env["MLX_METAL_RESIDENCY_REFRESH_INTERVAL_MS"] = "1000"
            # 第三方 stderr 沿用后台的输出设置，不进入业务事件。
            self.workers[name] = subprocess.Popen(
                [*command, "_worker", name],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=None, env=env,
                cwd=paths()[1], bufsize=0,
            )
        process = self.workers[name]
        try:
            # Nonblocking writes share the response deadline and retry partial writes.
            fd = process.stdin.fileno()
            os.set_blocking(fd, False)
            if entry is not None:
                sending = time.perf_counter()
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
            if entry is not None:
                sent = time.perf_counter()
                entry["send_seconds"] = sent - sending
            result = bytearray()
            while b"\n" not in result:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
                    raise Failure("识别/预热超时，模型进程已回收", 4)
                part = os.read(process.stdout.fileno(), 65536)
                if not part:
                    raise Failure(f"{name} 进程退出，请用 stt check 检查依赖")
                result.extend(part)
                if len(result) > MAX_MESSAGE:
                    raise Failure("模型响应过大")
            if entry is not None:
                received = time.perf_counter()
                entry.update(response_bytes=len(result), wait_read_seconds=received - sent)
            response = json.loads(result.split(b"\n", 1)[0])
            if entry is not None:
                entry.update(parse_seconds=time.perf_counter() - received, **response.get("metrics", {}))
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

    def warmup(self, payload, variant, deadline):
        """预热选中的模型；tidy 是 auto 时，没装整理模型就跳过并说明原因，点名要时照常报错"""
        started = time.perf_counter()
        groups = targets(payload)
        result = {}
        if "asr" in groups:
            model = payload.get("model")
            check_model(model)
            require_model(model)
            with tempfile.TemporaryDirectory(prefix="job-", dir=paths()[1]) as folder:
                wav = Path(folder) / "audio.wav"
                wav.write_bytes(importlib.resources.files("ai_voice.command").joinpath("warmup.wav").read_bytes())
                with wave.open(str(wav)) as audio:
                    frames = audio.getnframes()
                # 切段在模型自己的进程里做，预热时一起加载
                self.progress("vad")
                prepared = self.call(model, dict(action="prepare", audio=str(wav)), deadline)
                self.progress("model_warmup")
                result = self.call(model, dict(action="warmup", audio=str(wav), frames=frames), deadline)
            result.update(model=model, preparation=prepared)
        if "tidy" in groups:
            from .postprocess import tidy_problem
            reason = tidy_problem(variant) if payload.get("tidy") == "auto" else None
            if reason:
                result["tidy"] = dict(skipped=True, reason=reason)
            else:
                self.progress("tidy_warmup")
                result["tidy"] = self.call("tidy", dict(action="warmup", variant=variant), deadline)
        result["server_seconds"] = time.perf_counter() - started
        return result

    def execute(self, payload, deadline):
        # 后台一次只有一个任务。复用 worker 时不跨任务保留诊断开关或明细。
        if not payload.get("verbose"):
            return self.run(payload, deadline)
        self.diagnostics = dict(calls=[])
        try:
            result = self.run(payload, deadline)
            result["diagnostics"] = self.diagnostics
            return result
        except Failure as error:
            error.details["diagnostics"] = self.diagnostics
            raise
        except Exception as error:
            raise Failure("后台任务执行失败", diagnostics=self.diagnostics) from error
        finally:
            self.diagnostics = None

    def run(self, payload, deadline):
        variant = payload.get("tidy_model", "lora")
        if payload.get("action") == "warmup":
            return self.warmup(payload, variant, deadline)
        if payload.get("action") == "tidy":
            started = time.perf_counter()
            context = validate_context(payload["context"])[0] if payload.get("context") is not None else None
            result = self.tidy(payload.get("text", ""), variant, deadline, context)
            result["text_input"] = payload.get("text", "")
            finish_rules(result, payload)
            result["server_seconds"] = time.perf_counter() - started
            return result
        model = payload.get("model")
        check_model(model)
        from ai_voice.web.bias import LIMIT
        if len(payload.get("hotwords", [])) > LIMIT:
            raise Failure(f"热词最多 {LIMIT} 个，现在 {len(payload['hotwords'])} 个", 2)
        if model == "sherpa" and payload.get("hotwords"):
            raise Failure("sherpa 不支持热词", 2)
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
        require_model(model)
        started = time.perf_counter()
        # Private scratch is separate from the application-managed temp directory.
        with tempfile.TemporaryDirectory(prefix="job-", dir=paths()[1]) as folder:
            wav = Path(folder) / "audio.wav"
            if payload["audio"].startswith(("http://", "https://")):
                self.progress("downloading")
                source = Path(folder) / "source"
                fetch(payload["audio"], source, deadline)
            else:
                source = Path(payload["audio"])
                if not source.is_absolute() or not source.is_file():
                    raise Failure(f"音频文件不存在或不是绝对路径：{source}", 2)
            self.progress("decoding")
            stream = payload.get("stream")
            # 边录边写的 WAV 文件头里还没回填长度，按文件实际大小读
            header = ["-f", "wav", "-ignore_length", "1"] if stream else []
            if payload.get("http"):
                header = ["-format_whitelist", AUDIO_FORMATS, *header]
            try:
                subprocess.run(
                    [ffmpeg(), "-v", "error", "-nostdin", "-y", *header, "-i", str(source),
                     "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                    timeout=max(0.01, min(120, deadline - time.monotonic())),
                )
            except subprocess.CalledProcessError as error:
                raise Failure(f"音频解码失败：{error.stderr.decode(errors='replace')[-1000:]}", 2 if payload.get("http") else 1) from None
            except subprocess.TimeoutExpired:
                raise Failure("音频解码超时", 4) from None
            decode_seconds = time.perf_counter() - started
            if stream:
                with wave.open(str(wav)) as audio:
                    length = audio.getnframes() / audio.getframerate()
                if stream["start"] > length:
                    raise Failure(f"from {stream['start']} 超出音频长度 {length:.2f} 秒", 2)
            self.progress("vad")
            prepared = self.call(model, dict(action="prepare", audio=str(wav), **(stream or {})), deadline)
            # 带整理的任务耗时主要看 4B 模型，按音频长度估不准，就不报了
            if "duration" in prepared and not payload.get("tidy"):
                self.measure(prepared["duration"] - (stream["start"] if stream else 0))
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
                tidied = self.tidy(result["text"], variant, deadline, context)
                result["text_asr"] = result["text"]
                result["text"] = tidied.pop("text")
                if "screen_fix" in tidied:
                    result["screen_fix"] = tidied.pop("screen_fix")
                result["tidy"] = tidied
            finish_rules(result, payload)
            result.update(model=model, preparation=prepared, server_seconds=time.perf_counter() - started)
            return result
