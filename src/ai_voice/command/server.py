from __future__ import annotations

import json
import math
import os
import signal
import socketserver
import threading
import time
import uuid
from datetime import datetime, timezone

from .engine import Engines
from .rest import open_rest
from .runtime import (Failure, IDLE_TIMEOUT, MAX_MESSAGE, PORT, PROTOCOL, TASK_TIMEOUT,
                      config, encode, file_lock, initialize, install, paths)

# 预估剩余时间用的倍速：还没有实测时按 SPEED，几十秒以上的任务完成后换成它的实测值；
# 没人声的长文件会快得离谱，MAX_SPEED 防止把后面的预估带偏
SPEED, MAX_SPEED, SAMPLE_SECONDS = 30, 100, 30


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = False
    request_queue_size = 16

    def __init__(self, address):
        self.engines = Engines()
        self.busy = threading.Lock()
        self.stopping = threading.Event()
        self.started = time.monotonic()
        self.last_used = self.started
        self.idle_timeout = IDLE_TIMEOUT
        self.pending_idle_timeout = None
        self.stop_after_task = False
        self.state_lock = threading.Lock()
        self.task = None
        self.last_task = None
        self.speed = SPEED
        self.http = dict(url=None, port=None, error=None)
        super().__init__(address, Handler)
        self.timeout = 0.5

    def event(self, name, **fields):
        print(json.dumps(dict(timestamp=datetime.now(timezone.utc).isoformat(), event=name,
                              **fields), ensure_ascii=False), flush=True)

    def stage(self, stage):
        with self.state_lock:
            if self.task:
                self.task["stage"] = stage
                identity = self.task["id"]
            else:
                return
        self.event("task_stage", task_id=identity, stage=stage)

    def measure(self, seconds):
        with self.state_lock:
            if self.task:
                self.task["audio_seconds"] = round(seconds, 1)

    def remaining(self, task, now):
        """还要多少秒，只是大概；切段完之前不知道音频多长，返回 None"""
        audio = task.get("audio_seconds")
        return None if audio is None else max(1, math.ceil(audio / self.speed - (now - task["clock"])))

    def running(self):
        """繁忙时告诉调用方在忙什么、大概还要多久，调用方自己决定等不等"""
        if not self.task:
            return dict(retry_after_seconds=None, task=None)
        now = time.monotonic()
        return dict(retry_after_seconds=self.remaining(self.task, now),
                    task=dict(action=self.task["action"], stage=self.task["stage"], audio_seconds=self.task.get("audio_seconds"),
                              elapsed_seconds=round(now - self.task["clock"], 3)))

    def snapshot(self):
        with self.state_lock:
            now = time.monotonic()
            task = dict(self.task) if self.task else None
            if task:
                task["estimated_remaining_seconds"] = self.remaining(task, now)
                task["elapsed_seconds"] = round(now - task.pop("clock"), 3)
            state = "stopping" if self.stopping.is_set() else (
                "warming" if task and task["action"] == "warmup" else "tidying" if task and task["action"] == "tidy"
                else "transcribing" if task else "idle")
            message = {"stopping": "后台正在退出", "warming": "正在预热", "tidying": "正在整理", "transcribing": "正在转写",
                       "idle": "后台空闲"}[state]
            if task and self.stop_after_task:
                message += "，当前任务完成后将退出"
            return dict(schema_version=1, service="stt", http=dict(self.http), state=state, message=message,
                pid=os.getpid(), busy=self.busy.locked(), models=self.engines.loaded(),
                stop_after_task=self.stop_after_task, pending_idle_timeout_seconds=self.pending_idle_timeout,
                build=config()["build"], version=config().get("version"), install=install(), protocol=PROTOCOL,
                included_models=config().get("models"), idle_timeout_seconds=self.idle_timeout,
                idle_remaining_seconds=None if task or self.idle_timeout == -1 else
                    round(max(0, self.idle_timeout - (now - self.last_used)), 3),
                uptime_seconds=round(now - self.started, 3), task=task,
                last_task=dict(self.last_task) if self.last_task else None,
                log_path=str(paths()[1] / "daemon.log"))

    def dispatch(self, payload):
        if payload.get("protocol") != PROTOCOL:
            raise Failure("通信版本不匹配，请停止旧后台")
        action = payload.get("action")
        if action == "status":
            return self.snapshot()
        if action not in ("stop", "warmup", "transcribe", "tidy"):
            raise Failure("未知命令")
        idle_timeout = payload.get("idle_timeout_seconds")
        if "idle_timeout_seconds" in payload:
            if action != "warmup" or type(idle_timeout) is not int or (idle_timeout != -1 and idle_timeout <= 0):
                raise Failure("仅 warmup 支持 idle_timeout_seconds，必须是正整数或 -1", 2)
        with self.state_lock:
            if action == "stop":
                if self.task and not self.stopping.is_set():
                    self.stop_after_task = True
                    self.event("stop_requested", deferred=True, task_id=self.task["id"])
                    return dict(accepted=True, stopped=False, deferred=True, stop_after_task=True,
                                state={"warmup": "warming", "tidy": "tidying"}.get(self.task["action"], "transcribing"),
                                task_id=self.task["id"], message="已请求停止，当前任务完成后退出")
                self.stopping.set()
                self.event("stop_requested", deferred=False)
                return dict(accepted=True, stopped=False, deferred=False, state="stopping", message="后台正在退出")
            if self.stopping.is_set():
                raise Failure("后台正在退出，请稍后重试", 3)
            if (action == "warmup" and self.task and self.task["action"] == "warmup"
                    and payload.get("model") == self.task["model"]):
                cancelled = self.stop_after_task
                self.stop_after_task = False
                if idle_timeout is not None:
                    self.pending_idle_timeout = idle_timeout
                self.event("warmup_updated", task_id=self.task["id"], stop_cancelled=cancelled,
                           pending_idle_timeout_seconds=self.pending_idle_timeout)
                return dict(accepted=True, ready=False, state="warming", task_id=self.task["id"],
                            stop_after_task=False, stop_cancelled=cancelled,
                            idle_timeout_seconds=self.idle_timeout,
                            pending_idle_timeout_seconds=self.pending_idle_timeout,
                            message="仍在预热，已更新保留请求；完成后重新计时")
            if not self.busy.acquire(blocking=False):
                raise Failure("繁忙：已有识别或预热任务，请稍后重试", 3, **self.running())
            self.pending_idle_timeout = idle_timeout
            self.task = dict(id=uuid.uuid4().hex[:12], action=action, model=payload.get("model"),
                             stage="preparing", started_at=datetime.now(timezone.utc).isoformat(), clock=time.monotonic())
            identity = self.task["id"]
        try:
            self.event("task_started", task_id=identity, action=action, model=payload.get("model"))
            try:
                self.engines.progress = self.stage
                self.engines.measure = self.measure
                result = self.engines.execute(payload, time.monotonic() + TASK_TIMEOUT)
                result["task_id"] = identity
            except Exception as error:
                self.finish(False, str(error), getattr(error, "code", 1))
                raise
            else:
                result.update(self.finish(True, "任务完成", 0))
                return result
        finally:
            with self.state_lock:
                self.last_used = time.monotonic()
            self.busy.release()

    def expire_if_idle(self):
        # 与接单共用锁，避免在任务刚完成、计时已重置后使用旧的到期判断
        if not self.busy.acquire(blocking=False):
            return
        try:
            with self.state_lock:
                if self.idle_timeout != -1 and time.monotonic() - self.last_used >= self.idle_timeout:
                    self.stopping.set()
        finally:
            self.busy.release()

    def finish(self, ok, message, code):
        with self.state_lock:
            task = dict(self.task)
            task["elapsed_seconds"] = round(time.monotonic() - task.pop("clock"), 3)
            task.update(ok=ok, message=message, exit_code=code, finished_at=datetime.now(timezone.utc).isoformat())
            self.last_task = task
            if ok and task.get("audio_seconds", 0) >= SAMPLE_SECONDS:
                self.speed = min(MAX_SPEED, task["audio_seconds"] / max(task["elapsed_seconds"], 0.001))
            if ok and self.pending_idle_timeout is not None:
                self.idle_timeout = self.pending_idle_timeout
            self.pending_idle_timeout = None
            self.task = None
            if self.stop_after_task:
                self.stopping.set()
            result = dict(state="stopping" if self.stopping.is_set() else "idle",
                          stop_after_task=self.stop_after_task)
            if task["action"] == "warmup":
                result.update(accepted=True, ready=ok and not self.stopping.is_set(),
                              idle_timeout_seconds=self.idle_timeout)
        self.event("task_succeeded" if ok else "task_failed", task_id=task["id"],
                   elapsed_seconds=task["elapsed_seconds"], exit_code=code, message=message)
        return result


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(3)
        try:
            line = self.rfile.readline(MAX_MESSAGE + 1)
            if len(line) > MAX_MESSAGE or not line.endswith(b"\n"):
                raise Failure("请求过大或不完整")
            payload = json.loads(line)
            if not isinstance(payload, dict):
                raise Failure("请求必须是 JSON 对象")
            result = self.server.dispatch(payload)
            response = dict(ok=True, result=result)
        except Exception as error:
            response = dict(ok=False, error=str(error), code=getattr(error, "code", 1), **getattr(error, "details", {}))
        try:
            self.wfile.write(encode(response))
        except OSError:
            pass


def main(port=PORT, idle_timeout=None):
    os.umask(0o077)
    initialize()
    address = paths()[1] / "daemon.sock"
    # Held only by the daemon; a stale pathname can never replace a live owner.
    with file_lock(paths()[1] / "owner.lock"):
        address.unlink(missing_ok=True)
        server = Server(str(address))
        if idle_timeout is not None:
            server.idle_timeout = idle_timeout
        rest = open_rest(server, port)
        server.event("daemon_started", pid=os.getpid(), build=config()["build"], http=server.http)
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: server.stopping.set())
        try:
            while not server.stopping.is_set():
                server.handle_request()
                server.expire_if_idle()
        finally:
            # Join request threads before releasing model processes or ownership.
            if rest:
                rest.shutdown()
                rest.server_close()
            server.server_close()
            server.engines.close()
            server.event("daemon_stopped")
            address.unlink(missing_ok=True)
