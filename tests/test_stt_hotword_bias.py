import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import mlx.core as mx

from ai_voice.command import cli
from ai_voice.command.runtime import Failure
from ai_voice.web import bias as hotword_bias

MARK = 99
VOCAB = {"Cl": 1, "aude": 2, " Code": 3, "oud": 4, "R": 5, "EPL": 6, "T": 7, "UI": 8, "好": 9}


class Tokenizer:
    """按词表里最长的片段切分，够测前缀树"""

    def convert_tokens_to_ids(self, token):
        return MARK

    def encode(self, text, add_special_tokens=False):
        ids = []
        while text:
            piece = max((p for p in VOCAB if text.startswith(p)), key=len, default=None)
            if piece:
                ids.append(VOCAB[piece])
            text = text[len(piece or " "):]
        return ids


def step(bias, generated, top=None):
    """模拟一步：返回加分后的 logits；top 是模型自己最想写的 token"""
    logits = mx.zeros((1, 16))
    if top is not None:
        logits = logits.at[:, top].add(mx.array([5.0]))
    return bias(mx.array([0, 0, MARK] + generated), logits)[0].tolist()


class BiasTest(unittest.TestCase):
    def setUp(self):
        self.bias = hotword_bias.Bias(Tokenizer(), ["Claude", "Claude Code", "REPL", "TUI"])

    def test_boosts_start_and_continuation(self):
        scores = step(self.bias, [])
        self.assertEqual((scores[1], scores[5], scores[7]), (4, 4, 4))
        scores = step(self.bias, [1])
        self.assertEqual(scores[2], 12)
        self.assertEqual(scores[4], 0)

    def test_no_start_bonus_right_after_a_word(self):
        scores = step(self.bias, [5, 6])
        self.assertEqual(scores[7], 0)
        scores = step(self.bias, [1, 2])
        self.assertEqual(scores[3], 12)

    def test_reports_written_words_and_whether_bias_changed_the_choice(self):
        self.bias.reset()
        step(self.bias, [], top=1)
        step(self.bias, [1], top=4)
        step(self.bias, [1, 2], top=0)
        step(self.bias, [1, 2, 3])
        self.assertEqual(self.bias.words(), [dict(word="Claude Code", forced=True)])
        self.bias.reset()
        step(self.bias, [], top=5)
        step(self.bias, [5], top=6)
        step(self.bias, [5, 6])
        self.assertEqual(self.bias.words(), [dict(word="REPL", forced=False)])

    def test_verbose_scores_keep_logits_and_forced_markers(self):
        def run(changes):
            self.bias.reset(changes)
            scores = [step(self.bias, [], top=1), step(self.bias, [1], top=4), step(self.bias, [1, 2])]
            return scores, self.bias.words()
        changes = []
        self.assertEqual(run(changes), run(None))
        self.assertTrue(changes)
        self.assertGreater(changes[0]["rank_before"], changes[0]["rank_after"])
        self.assertGreater(changes[0]["probability_after"], changes[0]["probability_before"])
        self.assertNotIn("Claude", str(changes))

    def test_ignores_prompt_before_transcript(self):
        logits = mx.zeros((1, 16))
        self.assertIs(self.bias(mx.array([0, 1, 2]), logits), logits)

    def test_runaway_detects_loops_and_overlong_text(self):
        self.assertTrue(hotword_bias.runaway("刚才我试了一下 REPLTUITUITUITUI", 3))
        self.assertTrue(hotword_bias.runaway("字" * 100, 2))
        self.assertFalse(hotword_bias.runaway("刚才我试了一下 REPL，感觉还行", 3))

    @unittest.skipUnless(importlib.util.find_spec("mlx_audio"), "mlx_audio 只装在 MLX 环境")
    def test_installed_restores_processor_factory(self):
        import mlx_audio.lm.sample_utils as sample_utils
        original = sample_utils.make_logits_processors
        with hotword_bias.installed(self.bias):
            self.assertEqual(sample_utils.make_logits_processors(repetition_penalty=1.0), [self.bias])
        self.assertIs(sample_utils.make_logits_processors, original)


class HotwordArgsTest(unittest.TestCase):
    def payload(self, *extra):
        with tempfile.TemporaryDirectory() as folder:
            audio = Path(folder) / "a.wav"
            audio.touch()
            words = Path(folder) / "words.txt"
            words.write_text("# 注释\nClaude\n\nLangChain\nClaude\n")
            args = ["stt", "transcribe", str(audio), "--json", *[str(words) if x == "FILE" else x for x in extra]]
            with patch("sys.argv", args), patch.object(cli, "ensure_server"), \
                    patch.object(cli, "request", return_value={"text": ""}) as request, contextlib.redirect_stdout(io.StringIO()):
                cli.main()
            return request.call_args.args[0]

    def test_hotword_and_file_merge(self):
        self.assertEqual(self.payload("--hotword", "Ollama", "--hotword-file", "FILE")["hotwords"], ["Ollama", "Claude", "LangChain"])

    def test_too_many_hotwords_rejected(self):
        args = type("Args", (), dict(hotword=[f"w{i}" for i in range(hotword_bias.LIMIT + 1)], hotword_file=None))()
        with self.assertRaises(Failure):
            cli.hotwords(args)


if __name__ == "__main__":
    unittest.main()
