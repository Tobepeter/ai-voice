from __future__ import annotations

import json
import os
import signal
import socketserver
import threading
import time
import uuid
from datetime import datetime, timezone

from .engine import Engines
from .runtime import (Failure, IDLE_TIMEOUT, MAX_MESSAGE, PROTOCOL, TASK_TIMEOUT,
                      config, encode, file_lock, initialize, paths)


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = False
    request_queue_size = 16

    def __init__(self, address):
        self.engines = Engines()
        self.busy = threading.Lock()
        self.stopping = threading.Event()
        self.started = time.monotonic()
        self.last_used = self.started
        self.state_lock = threading.Lock()
        self.task = None
        self.last_task = None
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

    def snapshot(self):
        with self.state_lock:
            now = time.monotonic()
            task = dict(self.task) if self.task else None
            if task:
                task["elapsed_seconds"] = round(now - task.pop("clock"), 3)
            state = "stopping" if self.stopping.is_set() else (
                "warming" if task and task["action"] == "warmup" else "transcribing" if task else "idle")
            return dict(schema_version=1, state=state,
                message={"stopping": "后台正在退出", "warming": "正在预热", "transcribing": "正在转写", "idle": "后台空闲"}[state],
                pid=os.getpid(), busy=self.busy.locked(), models=self.engines.loaded(),
                build=config()["build"], idle_timeout_seconds=IDLE_TIMEOUT,
                idle_remaining_seconds=None if task else round(max(0, IDLE_TIMEOUT - (now - self.last_used)), 3),
                uptime_seconds=round(now - self.started, 3), task=task,
                last_task=dict(self.last_task) if self.last_task else None,
                log_path=str(paths()[1] / "daemon.log"))

    def dispatch(self, payload):
        if payload.get("protocol") != PROTOCOL:
            raise Failure("通信版本不匹配，请停止旧后台")
        action = payload.get("action")
        if action == "status":
            return self.snapshot()
        if action not in ("stop", "warmup", "transcribe"):
            raise Failure("未知命令")
        if not self.busy.acquire(blocking=False):
            raise Failure("繁忙：已有识别或预热任务，请稍后重试", 3)
        try:
            if self.stopping.is_set():
                raise Failure("后台正在退出，请重试", 3)
            if action == "stop":
                self.stopping.set()
                self.event("stop_requested")
                return dict(stopped=True)
            with self.state_lock:
                self.task = dict(id=uuid.uuid4().hex[:12], action=action, model=payload.get("model"),
                                 stage="preparing", started_at=datetime.now(timezone.utc).isoformat(), clock=time.monotonic())
                identity = self.task["id"]
            self.event("task_started", task_id=identity, action=action, model=payload.get("model"))
            try:
                self.engines.progress = self.stage
                result = self.engines.execute(payload, time.monotonic() + TASK_TIMEOUT)
                result["task_id"] = identity
            except Exception as error:
                self.finish(False, str(error), getattr(error, "code", 1))
                raise
            else:
                self.finish(True, "任务完成", 0)
                return result
        finally:
            with self.state_lock:
                self.last_used = time.monotonic()
            self.busy.release()

    def finish(self, ok, message, code):
        with self.state_lock:
            task = dict(self.task)
            task["elapsed_seconds"] = round(time.monotonic() - task.pop("clock"), 3)
            task.update(ok=ok, message=message, exit_code=code, finished_at=datetime.now(timezone.utc).isoformat())
            self.last_task = task
            self.task = None
        self.event("task_succeeded" if ok else "task_failed", task_id=task["id"],
                   elapsed_seconds=task["elapsed_seconds"], exit_code=code, message=message)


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
            response = dict(ok=False, error=str(error), code=getattr(error, "code", 1))
        try:
            self.wfile.write(encode(response))
        except OSError:
            pass


def main():
    os.umask(0o077)
    initialize()
    address = paths()[1] / "daemon.sock"
    # Held only by the daemon; a stale pathname can never replace a live owner.
    with file_lock(paths()[1] / "owner.lock"):
        address.unlink(missing_ok=True)
        server = Server(str(address))
        server.event("daemon_started", pid=os.getpid(), build=config()["build"])
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: server.stopping.set())
        try:
            while not server.stopping.is_set():
                server.handle_request()
                if time.monotonic() - server.last_used >= IDLE_TIMEOUT:
                    if server.busy.acquire(blocking=False):
                        server.stopping.set()
                        server.busy.release()
        finally:
            # Join request threads before releasing model processes or ownership.
            server.server_close()
            server.engines.close()
            server.event("daemon_stopped")
            address.unlink(missing_ok=True)
