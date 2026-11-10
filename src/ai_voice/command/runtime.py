from __future__ import annotations

import contextlib
import fcntl
import json
import math
import os
import socket
import time
from pathlib import Path

PROTOCOL = 1
TASK_TIMEOUT = 600
IDLE_TIMEOUT = 900
MAX_MESSAGE = 8 * 1024 * 1024
# 「st」两个字母的 ASCII（0x73、0x74）拼成的 16 位数
PORT = 0x7374


class Failure(RuntimeError):
    def __init__(self, message, code=1, **details):
        super().__init__(message)
        self.code = code
        self.details = details


def stream_options(start, final):
    """边录边转的参数：CLI 和 HTTP 共用同一套检查"""
    if start is None:
        if final:
            raise Failure("final 要和 from 一起用", 2)
        return None
    if not math.isfinite(start) or start < 0:
        raise Failure("from 必须是不小于 0 的秒数", 2)
    return dict(start=start, final=final)


def paths():
    root = Path.home() / "Library/Caches/stt"
    return root, root / "run", root / "tmp"


def initialize():
    for path in paths():
        if path.is_symlink():
            raise Failure(f"缓存目录不能是软链接：{path}")
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return paths()


def config():
    from ai_voice.command.build_config import CONFIG
    return CONFIG


def encode(value):
    return (json.dumps(value, ensure_ascii=False) + "\n").encode()


def receive(sock):
    chunks = bytearray()
    while b"\n" not in chunks:
        part = sock.recv(65536)
        if not part:
            raise Failure("后台连接已断开")
        chunks.extend(part)
        if len(chunks) > MAX_MESSAGE:
            raise Failure("响应过大")
    return json.loads(chunks.split(b"\n", 1)[0])


def request(payload, timeout=TASK_TIMEOUT + 10):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        sock.connect(str(paths()[1] / "daemon.sock"))
        sock.sendall(encode(dict(payload, protocol=PROTOCOL)))
        response = receive(sock)
    if not response.get("ok"):
        raise Failure(response.get("error", "后台错误"), response.get("code", 1),
                      **{key: response[key] for key in ("retry_after_seconds", "task") if key in response})
    return response["result"]


def probe():
    try:
        return request({"action": "status"}, timeout=1)
    except (FileNotFoundError, ConnectionRefusedError):
        return None


@contextlib.contextmanager
def file_lock(path, timeout=0):
    with path.open("a") as lock:
        end = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= end:
                    raise Failure("繁忙：另一个进程正在启动或运行", 3)
                time.sleep(0.05)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
