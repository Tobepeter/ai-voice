"""客户端和后台之间的消息：每条一行 JSON

请求：{"op": "run" | "warmup" | "status" | "stop", ...}
回应：run / warmup 边跑边发 {"t": "out" | "err", "d": 文本}，最后 {"t": "exit", "code": 退出码}；
繁忙时 {"t": "busy", ...}，后台版本旧了时 {"t": "stale"}；status / stop 只回一条 {"t": "status" | "stop", ...}
"""
from __future__ import annotations

import json
import socket


def send(sock: socket.socket, msg: dict) -> None:
    sock.sendall(json.dumps(msg, ensure_ascii=False).encode() + b'\n')


def lines(sock: socket.socket):
    """逐条读消息，对方关闭就结束"""
    buf = b''
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            return
        buf += chunk
        while b'\n' in buf:
            line, buf = buf.split(b'\n', 1)
            if line:
                yield json.loads(line)
