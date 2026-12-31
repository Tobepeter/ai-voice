import contextlib
import http.client
import http.server
import io
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf

from ai_voice.command import cli, engine, rest
from ai_voice.command.runtime import Failure, PORT

JSON = {"Content-Type": "application/json"}


class Owner:
    def __init__(self):
        self.payloads = []
        self.error = None

    def dispatch(self, payload):
        self.payloads.append(payload)
        if self.error:
            raise self.error
        return dict(text="好")


class RestTest(unittest.TestCase):
    def setUp(self):
        self.owner = Owner()
        self.server = rest.open_rest(self.owner, 0)
        self.addCleanup(self.close)
        self.port = self.server.server_address[1]

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def call(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            data = body if isinstance(body, (bytes, type(None))) else json.dumps(body)
            connection.request(method, path, data, {**JSON, **(headers or {})} if method == "POST" else (headers or {}))
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_transcribe_builds_the_same_request_as_cli(self):
        status, value = self.call("POST", "/v1/transcribe", dict(audio="/a.wav", hotwords=["Claude", " Claude "], rules=True))
        self.assertEqual((status, value), (200, dict(text="好")))
        payload = self.owner.payloads[0]
        self.assertEqual((payload["action"], payload["model"], payload["audio"], payload["hotwords"], payload["rules"], payload["http"]),
                         ("transcribe", "qwen", "/a.wav", ["Claude"], "all", True))

    def test_stream_and_context(self):
        self.call("POST", "/v1/transcribe", {"audio": "/a.wav", "from": 18.1, "final": True, "context": {"schema_version": 1, "text": "x"}})
        payload = self.owner.payloads[0]
        self.assertEqual(payload["stream"], dict(start=18.1, final=True))
        self.assertTrue(payload["context_requested"])

    def test_tidy_and_warmup(self):
        self.call("POST", "/v1/tidy", dict(text="嗯", rules="format", hotwords=["exa"]))
        self.call("POST", "/v1/warmup", dict(tidy=True, idle_timeout_seconds=-1))
        tidy, warmup = self.owner.payloads
        self.assertEqual((tidy["action"], tidy["text"], tidy["rules"], tidy["hotwords"]), ("tidy", "嗯", "format", ["exa"]))
        self.assertEqual((warmup["action"], warmup["model"], warmup["tidy"], warmup["idle_timeout_seconds"]), ("warmup", "qwen", True, -1))

    def test_status(self):
        self.assertEqual(self.call("GET", "/v1/status")[0], 200)
        self.assertEqual(self.owner.payloads[0]["action"], "status")

    def test_bad_requests_never_reach_the_daemon(self):
        cases = [
            (dict(audio="/a.wav", extra=1), 400), (dict(audio=1), 400), ({}, 400),
            ({"audio": "/a.wav", "from": True}, 400), ({"audio": "/a.wav", "from": -1}, 400),
            (b'{"audio":"/a.wav","from":NaN}', 400), (dict(audio="/a.wav", final=True), 400),
            (dict(audio="/a.wav", hotwords="Claude"), 400), (b"{", 400), (b"\xff", 400), (b"[]", 400),
        ]
        for body, status in cases:
            self.assertEqual(self.call("POST", "/v1/transcribe", body)[0], status, body)
        self.assertEqual(self.call("POST", "/v1/tidy", dict(text="  "))[0], 400)
        self.assertEqual(self.owner.payloads, [])

    def test_only_local_programs_are_accepted(self):
        for headers in [{"Origin": "https://evil.example"}, {"Origin": "null"}, {"Host": "evil.example"}, {"Host": f"evil.example:{self.port}"}]:
            self.assertEqual(self.call("POST", "/v1/transcribe", dict(audio="/a.wav"), headers)[0], 403, headers)
            self.assertEqual(self.call("GET", "/v1/status", headers=headers)[0], 403, headers)
        self.assertEqual(self.owner.payloads, [])
        self.assertEqual(self.call("GET", "/v1/status", headers={"Host": f"localhost:{self.port}"})[0], 200)

    def test_transport_errors(self):
        self.assertEqual(self.call("POST", "/nope", {})[0], 404)
        self.assertEqual(self.call("GET", "/nope")[0], 404)
        self.assertEqual(self.call("POST", "/v1/transcribe", dict(audio="/a"), {"Content-Type": "text/plain"})[0], 415)
        for extra, status in [({"Content-Length": str(8 * 1024 * 1024 + 1)}, 413), ({}, 411), ({"Content-Length": "x"}, 411)]:
            connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            connection.putrequest("POST", "/v1/tidy")
            connection.putheader("Content-Type", "application/json")
            for name, value in extra.items():
                connection.putheader(name, value)
            connection.endheaders()
            self.assertEqual(connection.getresponse().status, status, extra)
            connection.close()

    def test_daemon_errors_map_to_status(self):
        for error, status, code in [(Failure("参数", 2), 400, 2), (Failure("繁忙", 3), 503, 3), (Failure("超时", 4), 504, 4),
                                    (Failure("内部"), 500, 1), (RuntimeError("崩了"), 500, 1)]:
            self.owner.error = error
            result = self.call("POST", "/v1/transcribe", dict(audio="/a.wav"))
            self.assertEqual((result[0], result[1]["code"]), (status, code))

    def test_verbose_and_error_task_metadata(self):
        self.owner.error = Failure("任务失败", 4, task_id="abc12345", queue_seconds=0.2, stage="tidy",
                                   elapsed_seconds=1.5, diagnostics=dict(calls=[]))
        status, body = self.call("POST", "/v1/tidy", dict(text="test", verbose=True))
        self.assertIs(self.owner.payloads[-1]["verbose"], True)
        self.assertEqual(status, 504)
        self.assertEqual(body, dict(error="任务失败", code=4, **self.owner.error.details))

    def test_busy_reply_says_how_long(self):
        self.owner.error = Failure("繁忙", 3, retry_after_seconds=65, task=dict(action="transcribe", audio_seconds=3713))
        status, body = self.call("POST", "/v1/transcribe", dict(audio="/a.wav"))[:2]
        self.assertEqual((status, body["error"], body["code"]), (503, "繁忙", 3))
        self.assertEqual((body["retry_after_seconds"], body["task"]["audio_seconds"]), (65, 3713))

    def test_busy_port_leaves_daemon_running_and_reports_why(self):
        other = Owner()
        self.assertIsNone(rest.open_rest(other, self.port))
        self.assertIsNone(other.http["url"])
        self.assertIn("in use", other.http["error"])

    def test_close_waits_for_running_request(self):
        finished = threading.Event()
        def slow(_):
            time.sleep(0.3)
            finished.set()
            return dict(text="好")
        self.owner.dispatch = slow
        worker = threading.Thread(target=self.call, args=("POST", "/v1/transcribe", dict(audio="/a.wav")))
        worker.start()
        time.sleep(0.1)
        self.server.shutdown()
        self.server.server_close()
        self.assertTrue(finished.is_set())
        worker.join()
        self.server = rest.open_rest(self.owner, 0)


class Download(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/a.wav":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length", "2048")
        self.end_headers()
        self.wfile.write(b"x" * 2048)

    def log_message(self, *_):
        pass


class EngineSourceTest(unittest.TestCase):
    def execute(self, audio, base, **extra):
        pool = engine.Engines()
        pool.call = Mock(side_effect=[{"bounds": [[0, 10]], "done_until": 0.5, "duration": 1.0}, {"text": "你好", "prompt_used": False}])
        self.run_mock = Mock(side_effect=lambda args, **_: sf.write(args[-1], np.zeros(16000), 16000))
        with patch.object(engine, "paths", return_value=(base, base, base)), patch.object(engine, "ffmpeg", return_value="ffmpeg"), patch.object(engine, "require_model"), \
                patch.object(engine.subprocess, "run", self.run_mock):
            return pool.execute(dict(action="transcribe", model="qwen", audio=audio, hotwords=extra.pop("hotwords", []), **extra), time.monotonic() + 10), pool

    def serve(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Download)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def test_url_is_downloaded_then_decoded_with_format_whitelist(self):
        url = self.serve()
        with tempfile.TemporaryDirectory() as folder:
            result, _ = self.execute(f"{url}/a.wav", Path(folder), http=True)
        args = self.run_mock.call_args.args[0]
        self.assertEqual(result["text"], "你好")
        self.assertEqual(Path(args[args.index("-i") + 1]).name, "source")
        self.assertIn("-format_whitelist", args)

    def test_cli_paths_keep_every_format(self):
        with tempfile.TemporaryDirectory() as folder:
            audio = Path(folder) / "a.mp3"
            audio.touch()
            self.execute(str(audio), Path(folder))
        self.assertNotIn("-format_whitelist", self.run_mock.call_args.args[0])

    def test_failed_or_oversized_download_is_a_caller_error(self):
        url = self.serve()
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Failure) as caught:
                self.execute(f"{url}/missing.wav", Path(folder))
            self.assertEqual(caught.exception.code, 2)
            with patch.object(engine, "MAX_DOWNLOAD", 1024), self.assertRaises(Failure) as caught:
                self.execute(f"{url}/a.wav", Path(folder))
            self.assertEqual(caught.exception.code, 2)

    def test_caller_errors_use_code_2(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            audio = base / "a.wav"
            audio.touch()
            cases = [dict(audio=str(base / "missing.wav")), dict(audio="relative.wav"),
                     dict(audio=str(audio), hotwords=["w"] * 5001),
                     dict(audio=str(audio), stream=dict(start=2.0, final=False))]
            for case in cases:
                with self.assertRaises(Failure) as caught:
                    self.execute(case.pop("audio"), base, **case)
                self.assertEqual(caught.exception.code, 2, case)

    def test_undecodable_audio_is_a_caller_error_only_over_http(self):
        failure = engine.subprocess.CalledProcessError(1, "ffmpeg", stderr=b"Format not on whitelist")
        for extra, code in [(dict(http=True), 2), ({}, 1)]:
            with tempfile.TemporaryDirectory() as folder:
                audio = Path(folder) / "a.wav"
                audio.touch()
                with patch.object(engine, "paths", return_value=(Path(folder),) * 3), patch.object(engine, "ffmpeg", return_value="ffmpeg"), patch.object(engine, "require_model"), \
                        patch.object(engine.subprocess, "run", side_effect=failure), self.assertRaises(Failure) as caught:
                    engine.Engines().execute(dict(action="transcribe", model="qwen", audio=str(audio), hotwords=[], **extra), time.monotonic() + 10)
            self.assertEqual(caught.exception.code, code)

    def test_rules_run_in_the_daemon(self):
        with tempfile.TemporaryDirectory() as folder:
            audio = Path(folder) / "a.wav"
            audio.touch()
            with patch("ai_voice.command.postprocess.apply_rules", return_value=("你好呀", dict(changed=[]))) as apply:
                result, _ = self.execute(str(audio), Path(folder), rules="all", rules_config=None, hotwords=["exa"])
        apply.assert_called_once_with("你好", ["exa"], "all", None)
        self.assertEqual((result["text"], result["text_asr"]), ("你好呀", "你好"))


class ServeCommandTest(unittest.TestCase):
    STATE = dict(pid=9, http=dict(url=f"http://127.0.0.1:{PORT}", port=PORT, error=None))

    def run_cli(self, *args, state=None):
        out = io.StringIO()
        with patch("sys.argv", ["stt", "serve", *args]), patch.object(cli, "ensure_server") as ensure, \
                patch.object(cli, "probe", return_value=state or self.STATE), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                cli.main()
                code = 0
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), ensure

    def test_port_is_st_in_ascii(self):
        self.assertEqual(PORT, 29556)
        self.assertEqual(PORT.to_bytes(2, "big"), b"st")

    def test_defaults_detached_without_expiry_and_is_repeatable(self):
        for _ in range(2):
            code, out, ensure = self.run_cli()
            self.assertEqual(code, 0)
            self.assertIn(self.STATE["http"]["url"], out)
            ensure.assert_called_once_with(None, -1)

    def test_running_on_another_port_is_reported(self):
        code, out, _ = self.run_cli("--port", "30000")
        self.assertEqual(code, 2)
        self.assertIn(str(PORT), out)

    def test_port_taken_is_reported(self):
        code, out, _ = self.run_cli(state=dict(pid=9, http=dict(url=None, port=PORT, error="Address already in use")))
        self.assertEqual(code, 1)
        self.assertIn("CLI 可用", out)

    def test_invalid_values_rejected(self):
        self.assertEqual(self.run_cli("--port", "70000")[0], 2)
        self.assertEqual(self.run_cli("--idle-timeout", "0")[0], 2)

    def test_foreground_runs_in_process(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(cli, "initialize", return_value=(Path(folder), Path(folder), Path(folder))), \
                patch("os.chdir"), patch("ai_voice.command.server.main") as run:
            code, _, ensure = self.run_cli("--foreground", "--port", "30000", "--idle-timeout", "60")
        self.assertEqual(code, 0)
        run.assert_called_once_with(30000, 60)
        ensure.assert_not_called()


if __name__ == "__main__":
    unittest.main()
