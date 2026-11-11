import contextlib
import io
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf

from ai_voice.command import cli, engine
from ai_voice.command.runtime import Failure
from ai_voice.web.worker import Worker

RATE = 16000


class Vad:
    """按毫秒给出有声音的段，只返回落在送进来的音频里的部分，和真 VAD 一样从 0 开始算"""

    def __init__(self, spans, offset_ms=0):
        self.spans, self.offset_ms = spans, offset_ms
        self.lengths = []

    def generate(self, input, **_):
        self.lengths.append(len(input))
        seen = len(input) / 16
        return [dict(value=[[b - self.offset_ms, min(e, self.offset_ms + seen) - self.offset_ms]
                            for b, e in self.spans if b >= self.offset_ms and b < self.offset_ms + seen])]


class PrepareTest(unittest.TestCase):
    def prepare(self, seconds, spans, start=0, final=True, quiet=()):
        """quiet 里的秒数是一口气中间较安静的 0.2 秒，其余地方都有声音"""
        worker = Worker("nano")
        worker.vad = Vad(spans, int(start * 1000))
        samples = np.random.default_rng(0).uniform(-0.5, 0.5, int(seconds * RATE)).astype("float32")
        for at in quiet:
            samples[int(at * RATE):int((at + 0.2) * RATE)] *= 0.01
        with tempfile.TemporaryDirectory() as folder:
            audio = Path(folder) / "a.wav"
            sf.write(audio, samples, RATE)
            result = worker.prepare(str(audio), start, final)
        result["bounds"] = [[b / RATE, e / RATE] for b, e in result["bounds"]]
        return result, worker.vad

    def test_whole_file_unchanged(self):
        result, _ = self.prepare(10, [[1000, 3000], [5000, 9900]])
        self.assertEqual(result["bounds"], [[0.8, 3.2], [4.8, 10]])
        self.assertEqual(result["done_until"], 10)

    def test_holds_back_segment_still_being_spoken(self):
        result, _ = self.prepare(10, [[1000, 3000], [5000, 9500]], final=False)
        self.assertEqual(result["bounds"], [[0.8, 3.2]])
        self.assertEqual(result["done_until"], 4.8)

    def test_nothing_finished_keeps_position(self):
        result, _ = self.prepare(5, [[300, 4900]], final=False)
        self.assertEqual(result["bounds"], [])
        self.assertEqual(result["done_until"], 0.1)

    def test_skips_trailing_silence_but_keeps_last_moment(self):
        result, _ = self.prepare(20, [[14000, 16000]], start=11, final=False)
        self.assertEqual(result["bounds"], [[13.8, 16.2]])
        self.assertEqual(result["done_until"], 18.8)

    def test_starts_from_offset(self):
        result, vad = self.prepare(15, [[11500, 13000]], start=11, final=True)
        self.assertEqual(vad.lengths, [4 * RATE])
        self.assertEqual(result["bounds"], [[11.3, 13.2]])
        self.assertEqual(result["done_until"], 15)

    def test_long_breath_cut_at_quietest_point(self):
        result, _ = self.prepare(62, [[1000, 61000]], quiet=[18.0, 40.0])
        self.assertEqual(result["bounds"], [[0.8, 18.1], [18.1, 40.1], [40.1, 61.2]])

    def test_long_breath_hands_over_finished_pieces(self):
        result, _ = self.prepare(45, [[1000, 45000]], final=False, quiet=[18.0, 40.0])
        self.assertEqual(result["bounds"], [[0.8, 18.1], [18.1, 40.1]])
        self.assertEqual(result["done_until"], 40.1)

    def test_from_beyond_end_rejected(self):
        with self.assertRaises(ValueError):
            self.prepare(3, [], start=4)


class StreamArgsTest(unittest.TestCase):
    def run_cli(self, *extra, name="a.wav"):
        with tempfile.TemporaryDirectory() as folder:
            audio = Path(folder) / name
            audio.touch()
            with patch("sys.argv", ["stt", "transcribe", str(audio), "--json", *extra]), \
                    patch.object(cli, "ensure_server"), \
                    patch.object(cli, "request", return_value={"text": ""}) as request, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                try:
                    cli.main()
                except SystemExit as exit:
                    return exit.code
            return request.call_args.args[0]

    def test_passes_stream_position(self):
        self.assertEqual(self.run_cli("--from", "7.5", "--final")["stream"], dict(start=7.5, final=True))
        self.assertNotIn("stream", self.run_cli())

    def test_rejects_bad_combinations(self):
        self.assertEqual(self.run_cli("--final"), 2)
        self.assertEqual(self.run_cli("--from", "-1"), 2)
        self.assertEqual(self.run_cli("--from", "0", name="a.mp3"), 2)


class StreamEngineTest(unittest.TestCase):
    def test_reads_by_file_size_and_returns_position(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            audio = base / "input.wav"
            audio.touch()
            pool = engine.Engines()
            pool.call = Mock(side_effect=[{"bounds": [[0, 10]], "done_until": 4.8, "duration": 10.0},
                                          {"text": "你好", "prompt_used": False}])
            with patch.object(engine, "paths", return_value=(base, base, base)), \
                    patch.object(engine, "ffmpeg", return_value="ffmpeg"), patch.object(engine, "require_model"), \
                    patch.object(engine.subprocess, "run", side_effect=lambda args, **_: sf.write(args[-1], np.zeros(RATE), RATE)) as run:
                result = pool.execute(dict(action="transcribe", model="qwen", audio=str(audio), hotwords=[],
                                           stream=dict(start=0, final=False)), time.monotonic() + 10)
        self.assertIn("-ignore_length", run.call_args.args[0])
        self.assertEqual(pool.call.call_args_list[0].args[1]["start"], 0)
        self.assertEqual((result["done_until"], result["duration"], result["final"]), (4.8, 10.0, False))


if __name__ == "__main__":
    unittest.main()
