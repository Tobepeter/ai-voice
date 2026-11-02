import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ai_voice.command import cli, engine, postprocess
from ai_voice.command.runtime import Failure

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = dict(code=str(ROOT / "scripts/research/postprocess"), configs=str(ROOT / "configs/postprocess"),
                model=None, adapter=None, hash="test")


class PostprocessTest(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ)
        self.env.start()
        self.config = patch.object(postprocess, "config", return_value=dict(postprocess=SNAPSHOT))
        self.config.start()

    def tearDown(self):
        self.config.stop()
        self.env.stop()

    def test_parser_accepts_tidy_and_rules_options(self):
        args = cli.parser().parse_args(["transcribe", "a.wav", "--tidy", "--rules"])
        self.assertTrue(args.tidy)
        self.assertEqual((args.rules, args.tidy_model), ("all", "lora"))
        args = cli.parser().parse_args(["transcribe", "a.wav", "--rules", "period,letters", "--tidy-model", "base"])
        self.assertEqual((args.tidy, args.rules, args.tidy_model), (False, "period,letters", "base"))
        self.assertIsNone(cli.parser().parse_args(["transcribe", "a.wav"]).rules)
        self.assertTrue(cli.parser().parse_args(["warmup", "--tidy"]).tidy)
        self.assertEqual(cli.parser().parse_args(["tidy", "嗯，你好", "--rules"]).text, "嗯，你好")
        self.assertEqual(cli.parser().parse_args(["rules", "--only", "period"]).only, "period")

    def test_rules_apply_all_or_selected(self):
        text, info = postprocess.apply_rules("我用 H T M L 写啊。", [])
        self.assertEqual(text, "我用 html 写呀")
        self.assertEqual(info["changed"], ["letters", "particle", "period"])
        text, info = postprocess.apply_rules("我用 H T M L 写啊。", [], "period")
        self.assertEqual((text, info["enabled"]), ("我用 H T M L 写啊", ["period"]))
        self.assertEqual(postprocess.apply_rules("用EXA搜", ["exa"], "dictionary")[0], "用exa搜")

    def test_rules_reject_unknown_names_and_missing_config(self):
        with self.assertRaises(Failure) as error:
            postprocess.apply_rules("文字", [], "period,nope")
        self.assertIn("nope", str(error.exception))
        with self.assertRaises(Failure):
            postprocess.apply_rules("文字", [], "all", "/nonexistent/rules.yaml")

    def test_rules_use_a_custom_preset(self):
        with tempfile.TemporaryDirectory() as folder:
            preset = Path(folder) / "chat.yaml"
            preset.write_text("enabled: [replace]\nreplace:\n  - {from: 微信, to: WeChat}\n")
            self.assertEqual(postprocess.apply_rules("发微信。", [], "all", preset)[0], "发WeChat。")

    def test_tidy_without_model_reports_rebuild(self):
        tidy = postprocess.Tidy()
        with self.assertRaises(Failure) as error:
            tidy.warmup("lora")
        self.assertIn("4B", str(error.exception))

    def test_build_without_postprocess_is_reported(self):
        with patch.object(postprocess, "config", return_value={}), self.assertRaises(Failure):
            postprocess.apply_rules("文字")


class EngineTidyTest(unittest.TestCase):
    def test_text_tidy_goes_to_tidy_worker(self):
        pool = engine.Engines()
        pool.call = Mock(return_value=dict(text="整理后", variant="base", chunks=1, retried=0, fallback=0, seconds=0.1))
        result = pool.execute(dict(action="tidy", text="嗯，原文", tidy_model="base"), time.monotonic() + 10)
        self.assertEqual(pool.call.call_args.args[:2], ("tidy", dict(action="tidy", text="嗯，原文", variant="base")))
        self.assertEqual(result["text"], "整理后")

    def test_transcribe_with_tidy_keeps_asr_text(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            audio = base / "input.wav"
            audio.touch()
            pool = engine.Engines()
            pool.call = Mock(side_effect=[{"bounds": [[0, 10]]}, {"text": "嗯，原文", "prompt_used": False},
                                          dict(text="原文。", variant="lora", chunks=1, retried=0, fallback=0, seconds=0.1)])
            with patch.object(engine, "paths", return_value=(base, base, base)), \
                    patch.object(engine, "config", return_value={"ffmpeg": "ffmpeg"}), patch.object(engine.subprocess, "run"):
                result = pool.execute(dict(action="transcribe", model="qwen", audio=str(audio), tidy=True), time.monotonic() + 10)
        self.assertEqual((result["text"], result["text_asr"]), ("原文。", "嗯，原文"))
        self.assertEqual(result["tidy"]["variant"], "lora")
        self.assertEqual(pool.call.call_args_list[-1].args[0], "tidy")

    def test_tidy_worker_uses_mlx_environment(self):
        pool = engine.Engines()
        with patch.object(engine, "config", return_value=dict(python="/py", mlx_python="/mlx")), \
                patch.object(engine.Path, "is_file", return_value=False), self.assertRaises(Failure) as error:
            pool.call("tidy", dict(action="warmup"), time.monotonic() + 1)
        self.assertIn("/mlx", str(error.exception))


if __name__ == "__main__":
    unittest.main()
