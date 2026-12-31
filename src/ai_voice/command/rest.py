"""本机 HTTP 入口：只听 127.0.0.1，把 JSON 翻译成和 CLI 一样的请求交给 dispatch；token、TLS、对外由网关负责"""
from __future__ import annotations

import http.server
import json
import math
import socketserver
import threading

from .runtime import Failure, MAX_MESSAGE, PROTOCOL, check_group, stream_options, warmup_choice

STATUS = {2: 400, 3: 503, 4: 504}


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def words(value):
    return isinstance(value, list) and all(isinstance(w, str) for w in value)


def rules(value):
    return isinstance(value, (bool, str))


FIELDS = {
    "/v1/transcribe": dict(audio=str, **{"from": number}, final=bool, hotwords=words, system_prompt=str, context=dict,
                           raw=bool, model=str, tidy=bool, tidy_model=str, rules=rules, wait_seconds=number, verbose=bool),
    "/v1/tidy": dict(text=str, context=dict, hotwords=words, rules=rules, tidy_model=str, wait_seconds=number, verbose=bool),
    "/v1/warmup": dict(only=str, model=str, tidy=bool, tidy_model=str, idle_timeout_seconds=int),
    "/v1/release": dict(only=str),
}


def check(path, body):
    if not isinstance(body, dict):
        raise Failure("请求必须是 JSON 对象", 2)
    fields = FIELDS[path]
    for name, value in body.items():
        kind = fields.get(name)
        if kind is None:
            raise Failure(f"未知字段：{name}", 2)
        if not (type(value) is kind if isinstance(kind, type) else kind(value)):
            raise Failure(f"字段类型不对：{name}", 2)


def add_rules(payload, body):
    value = body.get("rules")
    if value:
        payload["rules"] = "all" if value is True else value


def build(path, body):
    """只取认识的字段拼请求，调用方带不进 CLI 才有的东西（比如规则配置文件的路径）"""
    check(path, body)
    payload = dict(action=path.rsplit("/", 1)[1], protocol=PROTOCOL)
    variant = {"tidy_model": body["tidy_model"]} if "tidy_model" in body else {}
    if path == "/v1/warmup":
        payload.update(model=body.get("model", "qwen"), **variant, **warmup_choice(body.get("only"), body.get("tidy"), body.get("model")))
        if "idle_timeout_seconds" in body:
            payload["idle_timeout_seconds"] = body["idle_timeout_seconds"]
        return payload
    if path == "/v1/release":
        if "only" in body:
            payload["only"] = check_group(body["only"])
        return payload
    hotwords = list(dict.fromkeys(w.strip() for w in body.get("hotwords", []) if w.strip()))
    if path == "/v1/tidy":
        if not body.get("text", "").strip():
            raise Failure("没有要处理的文字", 2)
        payload.update(text=body["text"], hotwords=hotwords, **variant)
    else:
        if not body.get("audio", "").strip():
            raise Failure("缺少 audio：要传绝对路径或 http(s) URL", 2)
        payload.update(model=body.get("model", "qwen"), audio=body["audio"], hotwords=hotwords, raw=body.get("raw", False), http=True, **variant)
        if body.get("tidy"):
            payload["tidy"] = True
        if "system_prompt" in body:
            payload["system_prompt"] = body["system_prompt"]
        stream = stream_options(body.get("from"), body.get("final", False))
        if stream:
            payload["stream"] = stream
    if "context" in body:
        payload["context"] = body["context"]
        if path == "/v1/transcribe":
            payload["context_requested"] = True
    if "verbose" in body:
        payload["verbose"] = body["verbose"]
    if "wait_seconds" in body:
        payload["wait_seconds"] = body["wait_seconds"]
    add_rules(payload, body)
    return payload


class Handler(http.server.BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *_):
        pass

    def reply(self, status, value):
        data = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def fail(self, status, message, code=2, **details):
        self.reply(status, dict(error=message, code=code, **details))

    def allowed(self):
        # 网页发起的请求带 Origin，DNS 重绑定的 Host 不是本机地址；这两条挡住浏览器，程序不受影响
        port = self.server.server_address[1]
        if self.headers.get("Origin") is not None or self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            self.fail(403, "只接受本机程序的请求")
            return False
        return True

    def run(self, payload):
        try:
            self.reply(200, self.server.owner.dispatch(payload))
        except Failure as error:
            self.fail(STATUS.get(error.code, 500), str(error), error.code, **error.details)
        except Exception as error:
            self.fail(500, str(error), 1)

    def read(self):
        if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
            self.fail(411, "要带 Content-Length")
            return None
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self.fail(411, "要带 Content-Length")
            return None
        if size < 0 or size > MAX_MESSAGE:
            self.fail(413, "请求过大")
            return None
        return self.rfile.read(size)

    def do_GET(self):
        try:
            if not self.allowed():
                return
            if self.path.split("?")[0] != "/v1/status":
                self.fail(404, "没有这个接口")
                return
            self.run(dict(action="status", protocol=PROTOCOL))
        except OSError:
            pass

    def do_POST(self):
        try:
            if not self.allowed():
                return
            path = self.path.split("?")[0]
            if path not in FIELDS:
                self.fail(404, "没有这个接口")
                return
            if self.headers.get_content_type() != "application/json":
                self.fail(415, "Content-Type 要是 application/json")
                return
            data = self.read()
            if data is None:
                return
            try:
                payload = build(path, json.loads(data))
            except json.JSONDecodeError:
                self.fail(400, "不是合法的 JSON")
                return
            except UnicodeDecodeError:
                self.fail(400, "不是合法的 UTF-8")
                return
            except Failure as error:
                self.fail(STATUS.get(error.code, 500), str(error), error.code, **error.details)
                return
            self.run(payload)
        except OSError:
            pass


class Rest(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = False
    block_on_close = True
    request_queue_size = 16

    def server_bind(self):
        # HTTPServer 在这里查主机名，macOS 上可能卡几秒，用不上
        socketserver.TCPServer.server_bind(self)


def open_rest(owner, port):
    """端口被占时不影响后台本身，CLI 照常能用，原因写进 status"""
    try:
        rest = Rest(("127.0.0.1", port), Handler)
    except OSError as error:
        owner.http = dict(url=None, port=port, error=str(error))
        return None
    rest.owner = owner
    bound = rest.server_address[1]
    owner.http = dict(url=f"http://127.0.0.1:{bound}", port=bound, error=None)
    threading.Thread(target=rest.serve_forever, kwargs=dict(poll_interval=0.2), name="rest", daemon=True).start()
    return rest
