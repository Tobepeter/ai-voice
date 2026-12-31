import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from ai_voice.command import cli, identifiers, performance, rest, server
from ai_voice.command.events import EventLog
from ai_voice.command.runtime import Failure
from ai_voice.web.worker import generate


class SamplingTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "daemon.log"
        self.daemon = server.Server(str(self.path.with_suffix(".sock")))
        self.addCleanup(self.daemon.server_close)

    def tidy(self, **options):
        return self.daemon.dispatch(dict(action="tidy", text="PRIVATE", protocol=1, **options))

    def test_recent_ids_evict_oldest_retry_only_collision(self):
        ids = identifiers.RecentIDs(2)
        with patch.object(identifiers, "random_id", side_effect=["a", "a", "b", "b", "a", "c", "a"]):
            self.assertEqual([ids.allocate() for _ in range(4)], ["a", "b", "c", "a"])
        with patch.object(identifiers, "random_id", side_effect=OSError) as make, self.assertRaises(OSError):
            ids.allocate()
        self.assertEqual(make.call_count, 1)

    def test_collision_limit_does_not_lock_up_server(self):
        self.daemon.engines.execute = lambda *args: {}
        first = self.tidy()["task_id"]
        self.assertRegex(first, "^[0-9a-z]{8}$")
        with patch.object(identifiers, "random_id", return_value=first) as make:
            with self.assertRaisesRegex(Failure, "3 次冲突"):
                self.tidy()
            self.assertEqual(make.call_count, 3)
        self.assertFalse(self.daemon.busy.locked())
        self.assertNotEqual(first, self.tidy()["task_id"])

    def test_verbose_and_ids_are_independent(self):
        for path, data in [("/v1/tidy", dict(text="a")), ("/v1/transcribe", dict(audio="/a"))]:
            self.assertNotIn("verbose", rest.build(path, data))
            for flag in [True, False]:
                self.assertIs(rest.build(path, dict(data, verbose=flag))["verbose"], flag)
            for fields in [dict(verbose=1), dict(verbose="true"), dict(task_id="abcdefgh")]:
                with self.assertRaises(Failure):
                    rest.build(path, dict(data, **fields))
                with self.assertRaises(Failure):
                    self.tidy(**fields)
        with patch.object(server, "config", return_value={"build": "test"}):
            self.assertTrue(self.daemon.snapshot()["capabilities"]["verbose"])

    def test_cli_json_and_verbose_are_independent(self):
        for flags in [[], ["--json"], ["--verbose"], ["--json", "--verbose"]]:
            for command in [["tidy", "hello"], ["transcribe", __file__]]:
                out = io.StringIO()
                with patch("sys.argv", ["stt", *command, *flags]), patch.object(cli, "ensure_server"), \
                        patch.object(cli, "request", return_value=dict(text="ok")) as request, contextlib.redirect_stdout(out):
                    cli.main()
                self.assertEqual(bool(request.call_args.args[0].get("verbose")), "--verbose" in flags)
                self.assertEqual(json.loads(out.getvalue())["text"] if "--json" in flags else out.getvalue().strip(), "ok")

    def test_log_one_summary_per_task_redacted_even_on_failure(self):
        def run(payload, deadline):
            pool.progress("tidy")
            if pool.diagnostics is not None:
                pool.diagnostics["calls"].append(dict(action="tidy"))
                raise Failure("PRIVATE /a/b.wav", 4)
            return dict(text=payload["text"], seconds=0.5)

        pool = self.daemon.engines
        pool.run = run
        with EventLog(self.path) as events:
            self.daemon.events = events
            with self.assertRaises(Failure) as caught:
                self.tidy(verbose=True)
            err = caught.exception
            self.assertEqual(err.code, 4)
            self.assertEqual(err.details["task_id"], self.daemon.last_task["id"])
            self.assertIn("queue_seconds", err.details)
            self.assertEqual(err.details["diagnostics"]["calls"], [dict(action="tidy")])
            self.assertNotIn("PRIVATE", str(self.daemon.last_task))
            self.assertNotIn("diagnostics", self.tidy())
        content = self.path.read_text()
        self.assertNotIn("PRIVATE", content)
        self.assertNotIn("wav", content)
        failed, ok = map(json.loads, content.splitlines())
        self.assertEqual(failed["task_id"], err.details["task_id"])
        self.assertEqual(failed["stage"], "tidy")
        self.assertEqual(ok["seconds"], 0.5)
        self.assertNotIn("diagnostics", ok)

    def test_rotation_and_restart(self):
        with EventLog(self.path, 250) as events:
            for i in range(10):
                events.emit("task_succeeded", index=i, padding="a" * 50)
        self.assertTrue(self.path.with_suffix(".log.1").exists())
        self.assertFalse(self.path.with_suffix(".log.2").exists())
        with EventLog(self.path) as events:
            events.emit("daemon_started")
        rows = [json.loads(line) for line in self.path.read_text().splitlines()]
        self.assertEqual(rows[-2]["index"], 9)
        self.assertEqual(rows[-1]["event"], "daemon_started")

    def test_extra_resource_queries_only_for_verbose_requests(self):
        with patch.object(performance, "snapshot", return_value={}) as sample:
            with performance.measure({}, {}) as options:
                self.assertEqual(options, {})
            sample.assert_not_called()
            response = {}
            with self.assertRaises(ValueError), performance.measure(dict(verbose=True), response):
                raise ValueError
            self.assertIn("after", response["metrics"])
            self.assertEqual(sample.call_count, 2)

    def test_qwen_wrapper_taps_bound_stream_and_restores_on_error(self):
        class ASR:
            def stream_generate(self):
                yield 1, None

            def generate(self, chunk):
                list(self.stream_generate())
                if not chunk:
                    raise RuntimeError
                return SimpleNamespace(text="PRIVATE", generation_tokens=1)

        inner = ASR()
        model = SimpleNamespace(generate=inner.generate, stream_generate=inner.stream_generate)
        stats = dict(generations=[])
        self.assertEqual(generate(model, True, stats), "PRIVATE")
        self.assertNotIn("PRIVATE", str(stats))
        self.assertGreaterEqual(stats["generations"][0]["first_token_seconds"], 0)
        with self.assertRaises(RuntimeError):
            generate(model, False, stats)
        self.assertNotIn("stream_generate", vars(inner))
