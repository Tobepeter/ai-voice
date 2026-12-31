from __future__ import annotations

import json
import math
import os
import signal
import socketserver
import threading
import time
from collections import deque
from datetime import datetime, timezone

from .engine import Engines
from .events import EventLog
from .identifiers import Collision, RecentIDs
from .rest import open_rest
from .runtime import (Failure, GROUPS, IDLE_TIMEOUT, MAX_MESSAGE, PORT, PROTOCOL, TASK_TIMEOUT,
                      config, encode, file_lock, initialize, install, paths, targets)

# 预估剩余时间用的倍速：还没有实测时按 SPEED，几十秒以上的任务完成后换成它的实测值；
# 没人声的长文件会快得离谱，MAX_SPEED 防止把后面的预估带偏
SPEED, MAX_SPEED, SAMPLE_SECONDS = 30, 100, 30
# 忙时可以在门口等一会儿：最多等几秒、最多几个在等
MAX_WAIT_SECONDS, MAX_WAITING = 10, 3


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = False
    request_queue_size = 16

    def __init__(self, address, events=None):
        self.ids = RecentIDs()
        self.events = events
        self.engines = Engines()
        self.busy = threading.Lock()
        self.stopping = threading.Event()
        self.started = time.monotonic()
        # 识别和整理各自计时；idle_timeout 是共用的保留秒数，idle_overrides 是单独设过的
        self.used = dict.fromkeys(GROUPS, self.started)
        self.idle_timeout = IDLE_TIMEOUT
        self.idle_overrides = {}
        self.pending_idle_timeout = None
        self.pending_overrides = {}
        self.pending_release = set()
        self.stop_after_task = False
        self.state_lock = threading.Lock()
        self.turn = threading.Condition(self.state_lock)
        self.waiting = deque()
        self.task = None
        self.last_task = None
        self.speed = SPEED
        self.http = dict(url=None, port=None, error=None)
        super().__init__(address, Handler)
        self.timeout = 0.5

    def event(self, name, **fields):
        if self.events:
            self.events.emit(name, **fields)

    def stage(self, stage):
        with self.state_lock:
            if self.task:
                self.task["stage"] = stage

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

    def enter(self, seconds):
        """拿忙锁；忙时最多等 seconds 秒，先来先到。调用时要握着 state_lock，等待期间会放开，不挡 status 和任务收尾"""
        if not self.waiting and self.busy.acquire(blocking=False):
            return True
        if not seconds or len(self.waiting) >= MAX_WAITING:
            return False
        ticket, end = object(), time.monotonic() + seconds
        self.waiting.append(ticket)
        try:
            while True:
                if self.stopping.is_set():
                    raise Failure("后台正在退出，请稍后重试", 3)
                if self.waiting[0] is ticket and self.busy.acquire(blocking=False):
                    return True
                left = end - time.monotonic()
                if left <= 0:
                    return False
                self.turn.wait(left)
        finally:
            self.waiting.remove(ticket)
            self.turn.notify_all()

    def leave(self):
        with self.state_lock:
            self.busy.release()
            self.turn.notify_all()

    def timeout_of(self, group):
        return self.idle_overrides.get(group, self.idle_timeout)

    def idle_left(self, group, now):
        """这一组还能闲几秒，None 是不自动释放"""
        seconds = self.timeout_of(group)
        return None if seconds == -1 else max(0, seconds - (now - self.used[group]))

    def set_pending(self, only, seconds):
        """预热成功后才生效；不指定哪一组就是两组一起设，之前单独设的作废"""
        if seconds is None:
            return
        if only:
            self.pending_overrides[only] = seconds
        else:
            self.pending_idle_timeout = seconds
            self.pending_overrides = {}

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
            loaded = self.engines.loaded()
            left = {group: self.idle_left(group, now) for group in GROUPS}
            on = dict(asr=any(name != "tidy" for name in loaded), tidy="tidy" in loaded)
            idle = {group: dict(loaded=on[group], idle_timeout_seconds=self.timeout_of(group),
                                idle_remaining_seconds=None if task or not on[group] or left[group] is None else round(left[group], 3),
                                release_pending=group in self.pending_release) for group in GROUPS}
            return dict(schema_version=1, service="stt", capabilities=dict(verbose=True), http=dict(self.http), state=state, message=message,
                pid=os.getpid(), busy=self.busy.locked(), waiting=len(self.waiting), models=loaded, groups=idle,
                stop_after_task=self.stop_after_task, pending_idle_timeout_seconds=self.pending_idle_timeout,
                build=config()["build"], version=config().get("version"), install=install(), protocol=PROTOCOL,
                included_models=config().get("models"), idle_timeout_seconds=self.idle_timeout,
                idle_remaining_seconds=None if task or None in left.values() else round(max(left.values()), 3),
                uptime_seconds=round(now - self.started, 3), task=task,
                last_task=dict(self.last_task) if self.last_task else None,
                log_path=str(paths()[1] / "daemon.log"))

    def dispatch(self, payload):
        if payload.get("protocol") != PROTOCOL:
            raise Failure("通信版本不匹配，请停止旧后台")
        action = payload.get("action")
        if action == "status":
            return self.snapshot()
        if action not in ("stop", "release", "warmup", "transcribe", "tidy"):
            raise Failure("未知命令")
        if "task_id" in payload:
            raise Failure("任务编号由后台分配", 2)
        if "verbose" in payload and (action not in ("transcribe", "tidy") or type(payload["verbose"]) is not bool):
            raise Failure("仅转写和整理支持布尔值 verbose", 2)
        idle_timeout = payload.get("idle_timeout_seconds")
        if "idle_timeout_seconds" in payload:
            if action != "warmup" or type(idle_timeout) is not int or (idle_timeout != -1 and idle_timeout <= 0):
                raise Failure("仅 warmup 支持 idle_timeout_seconds，必须是正整数或 -1", 2)
        wait = payload.get("wait_seconds", 0)
        if "wait_seconds" in payload:
            if action not in ("transcribe", "tidy") or type(wait) not in (int, float) or not 0 <= wait <= MAX_WAIT_SECONDS:
                raise Failure(f"仅转写和整理支持 wait_seconds，必须是 0 到 {MAX_WAIT_SECONDS} 的数字", 2)
        if action == "release":
            return self.release(targets(payload) if payload.get("only") is not None else set(GROUPS))
        only, wants, variant = payload.get("only"), targets(payload), payload.get("tidy_model", "lora")
        with self.state_lock:
            if action == "stop":
                if self.task and not self.stopping.is_set():
                    self.stop_after_task = True
                    self.event("stop_requested", deferred=True, task_id=self.task["id"])
                    return dict(accepted=True, stopped=False, deferred=True, stop_after_task=True,
                                state={"warmup": "warming", "tidy": "tidying"}.get(self.task["action"], "transcribing"),
                                task_id=self.task["id"], message="已请求停止，当前任务完成后退出")
                self.stopping.set()
                self.turn.notify_all()
                self.event("stop_requested", deferred=False)
                return dict(accepted=True, stopped=False, deferred=False, state="stopping", message="后台正在退出")
            if self.stopping.is_set():
                raise Failure("后台正在退出，请稍后重试", 3)
            # 正在预热的已经包含这次要的，才并进去；还要多加载别的就按繁忙处理，不能假装会加载
            if (action == "warmup" and self.task and self.task["action"] == "warmup" and wants <= set(self.task["targets"])
                    and ("asr" not in wants or payload.get("model") == self.task["model"])
                    and ("tidy" not in wants or variant == self.task["tidy_model"])):
                cancelled = self.stop_after_task
                self.stop_after_task = False
                self.set_pending(only, idle_timeout)
                self.pending_release -= wants
                self.event("warmup_updated", task_id=self.task["id"], stop_cancelled=cancelled,
                           pending_idle_timeout_seconds=self.pending_idle_timeout)
                return dict(accepted=True, ready=False, state="warming", task_id=self.task["id"],
                            stop_after_task=False, stop_cancelled=cancelled,
                            idle_timeout_seconds=self.timeout_of(only) if only else self.idle_timeout,
                            pending_idle_timeout_seconds=self.pending_idle_timeout,
                            message="仍在预热，已更新保留请求；完成后重新计时")
            start = time.monotonic()
            try:
                if not self.enter(wait):
                    raise Failure("繁忙：已有识别或预热任务，请稍后重试", 3, **self.running())
            except Failure as error:
                error.details["queue_seconds"] = round(time.monotonic() - start, 6)
                self.event("task_rejected", action=action, exit_code=error.code,
                           queue_seconds=error.details["queue_seconds"])
                raise
            queued = round(time.monotonic() - start, 6)
            try:
                identity = self.ids.allocate()
            except Exception as error:
                self.busy.release()
                self.turn.notify_all()
                self.event("task_rejected", action=action, exit_code=1, queue_seconds=queued)
                message = str(error) if isinstance(error, Collision) else "任务编号生成失败"
                raise Failure(message, queue_seconds=queued) from error
            self.set_pending(only, idle_timeout)
            if action == "warmup":
                self.pending_release -= wants
            self.task = dict(id=identity, queue_seconds=queued, action=action, model=payload.get("model"),
                             targets=sorted(wants), tidy_model=variant if "tidy" in wants else None, only=only,
                             stage="preparing", started_at=datetime.now(timezone.utc).isoformat(), clock=time.monotonic())
        meta = dict(task_id=identity, queue_seconds=queued)
        try:
            self.engines.progress = self.stage
            self.engines.measure = self.measure
            try:
                result = self.engines.execute(payload, time.monotonic() + TASK_TIMEOUT)
            except Exception as error:
                failure = error if isinstance(error, Failure) else Failure("后台任务执行失败")
                failure.details.update(meta)
                self.finish(False, "任务执行失败", failure.code, failure.details)
                raise failure from None
            result.update(meta)
            result.update(self.finish(True, "任务完成", 0, result))
            return result
        finally:
            with self.state_lock:
                self.used.update(dict.fromkeys(wants, time.monotonic()))
            self.leave()

    def release(self, groups):
        """释放模型、后台不退出；忙时先记下，当前任务结束后由 expire_if_idle 释放"""
        with self.state_lock:
            if self.stopping.is_set():
                raise Failure("后台正在退出，请稍后重试", 3)
            if self.task or not self.busy.acquire(blocking=False):
                self.pending_release |= groups
                return dict(accepted=True, deferred=True, released=[], models=self.engines.loaded(),
                            message="已请求释放，当前任务完成后执行")
            self.pending_release -= groups
        try:
            processes = self.engines.detach(groups)
        finally:
            self.leave()
        self.reap(processes, "request")
        return dict(accepted=True, deferred=False, released=sorted(processes), models=self.engines.loaded(),
                    message=f"已释放 {'、'.join(sorted(processes))}" if processes else "没有要释放的模型")

    def reap(self, processes, reason):
        for process in processes.values():
            self.engines.reap(process)
        if processes:
            self.event("models_released", models=sorted(processes), reason=reason)

    def expire_if_idle(self):
        # 与接单共用锁，避免在任务刚完成、计时已重置后使用旧的到期判断
        if not self.busy.acquire(blocking=False):
            return
        try:
            with self.state_lock:
                now = time.monotonic()
                expired = {group for group in GROUPS if self.idle_left(group, now) == 0}
                if len(expired) == len(GROUPS):
                    self.stopping.set()
                    return
                requested, self.pending_release = self.pending_release, set()
            released = self.engines.detach(requested)
            idle = self.engines.detach(expired)
        finally:
            self.leave()
        self.reap(released, "request")
        self.reap(idle, "idle")

    def finish(self, ok, message, code, data):
        with self.state_lock:
            task = dict(self.task)
            task["elapsed_seconds"] = round(time.monotonic() - task.pop("clock"), 3)
            if not ok:
                data.update(stage=task["stage"], elapsed_seconds=task["elapsed_seconds"])
            task.update(ok=ok, message=message, exit_code=code, finished_at=datetime.now(timezone.utc).isoformat())
            self.last_task = task
            if ok and task.get("audio_seconds", 0) >= SAMPLE_SECONDS:
                self.speed = min(MAX_SPEED, task["audio_seconds"] / max(task["elapsed_seconds"], 0.001))
            if ok and self.pending_idle_timeout is not None:
                self.idle_timeout, self.idle_overrides = self.pending_idle_timeout, {}
            if ok:
                self.idle_overrides.update(self.pending_overrides)
            self.pending_idle_timeout, self.pending_overrides = None, {}
            self.task = None
            if self.stop_after_task:
                self.stopping.set()
            result = dict(state="stopping" if self.stopping.is_set() else "idle",
                          stop_after_task=self.stop_after_task)
            if task["action"] == "warmup":
                result.update(accepted=True, ready=ok and not self.stopping.is_set(),
                              idle_timeout_seconds=self.timeout_of(task["only"]) if task["only"] else self.idle_timeout)
        # 只记录内部阶段、计时和数值诊断，绝不展开请求、识别结果、路径或异常原文
        timing = {k: data[k] for k in ("queue_seconds", "server_seconds", "seconds", "decode_seconds") if k in data}
        if "tidy" in data:
            timing["tidy_seconds"] = data["tidy"].get("seconds")
        if "diagnostics" in data:
            timing["diagnostics"] = data["diagnostics"]
        self.event("task_succeeded" if ok else "task_failed", task_id=task["id"],
                   action=task["action"], stage=task["stage"], elapsed_seconds=task["elapsed_seconds"],
                   exit_code=code, **timing)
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
    with file_lock(paths()[1] / "owner.lock"), EventLog(paths()[1] / "daemon.log") as events:
        address.unlink(missing_ok=True)
        server = Server(str(address), events)
        if idle_timeout is not None:
            server.idle_timeout = idle_timeout
        rest = open_rest(server, port)
        server.event("daemon_started", pid=os.getpid(), build=config()["build"], port=server.http["port"])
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
