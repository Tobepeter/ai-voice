import importlib.util
import os
import sys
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
        args = cli.parser().parse_args(["transcribe", "a.wav", "--rules", "format,english", "--tidy-model", "base"])
        self.assertEqual((args.tidy, args.rules, args.tidy_model), (False, "format,english", "base"))
        self.assertIsNone(cli.parser().parse_args(["transcribe", "a.wav"]).rules)
        self.assertTrue(cli.parser().parse_args(["warmup", "--tidy"]).tidy)
        self.assertEqual(cli.parser().parse_args(["tidy", "嗯，你好", "--rules"]).text, "嗯，你好")
        self.assertEqual(cli.parser().parse_args(["rules", "--only", "format"]).only, "format")

    def test_rules_apply_all_or_selected(self):
        text, info = postprocess.apply_rules("我用 H T M L 写啊。", [])
        self.assertEqual(text, "我用 html 写呀")
        self.assertEqual(info["changed"], ["english", "format"])
        text, info = postprocess.apply_rules("我用 H T M L 写啊。", [], "format")
        self.assertEqual((text, info["enabled"]), ("我用 H T M L 写呀", ["format"]))
        self.assertEqual(postprocess.apply_rules("用EXA搜", ["exa"], "english")[0], "用exa搜")

    def test_rules_reject_unknown_names_and_missing_config(self):
        with self.assertRaises(Failure) as error:
            postprocess.apply_rules("文字", [], "format,period")
        self.assertIn("period", str(error.exception))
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
                    patch.object(engine, "ffmpeg", return_value="ffmpeg"), patch.object(engine, "require_model"), patch.object(engine.subprocess, "run"):
                result = pool.execute(dict(action="transcribe", model="qwen", audio=str(audio), tidy=True), time.monotonic() + 10)
        self.assertEqual((result["text"], result["text_asr"]), ("原文。", "嗯，原文"))
        self.assertEqual(result["tidy"]["variant"], "lora")
        self.assertEqual(pool.call.call_args_list[-1].args[0], "tidy")

    def test_transcribe_with_tidy_and_screen_fixes_before_tidy(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            audio = base / "input.wav"
            audio.touch()
            pool = engine.Engines()
            fixed = dict(text="让祁骁发一下", used=True, reason=None, changes=[{"from": "齐潇", "to": "祁骁"}], rejected=0, seconds=0.2)
            pool.call = Mock(side_effect=[{"bounds": [[0, 10]]}, {"text": "嗯，让齐潇发一下", "prompt_used": True}, fixed,
                                          dict(text="让祁骁发一下。", variant="lora", chunks=1, retried=0, fallback=0, seconds=0.1)])
            context = dict(schema_version=1, window_title="群聊", text="祁骁：稿子放共享盘了")
            with patch.object(engine, "paths", return_value=(base, base, base)), \
                    patch.object(engine, "ffmpeg", return_value="ffmpeg"), patch.object(engine, "require_model"), patch.object(engine.subprocess, "run"):
                result = pool.execute(dict(action="transcribe", model="qwen", audio=str(audio), tidy=True, context=context,
                                           context_requested=True), time.monotonic() + 10)
        screen_call, tidy_call = pool.call.call_args_list[2].args[1], pool.call.call_args_list[3].args[1]
        self.assertEqual((screen_call["action"], screen_call["text"], screen_call["screen"]), ("screen_fix", "嗯，让齐潇发一下", "祁骁：稿子放共享盘了"))
        self.assertEqual(tidy_call["text"], "让祁骁发一下")
        self.assertEqual((result["text"], result["text_asr"]), ("让祁骁发一下。", "嗯，让齐潇发一下"))
        self.assertEqual(result["screen_fix"]["changes"], [{"from": "齐潇", "to": "祁骁"}])
        self.assertNotIn("screen_fix", result["tidy"])

    def test_text_tidy_with_context_and_without(self):
        pool = engine.Engines()
        pool.call = Mock(side_effect=[dict(text="用 Ollama 跑", used=True, reason=None, changes=[], rejected=0, seconds=0.1),
                                      dict(text="用 Ollama 跑。", variant="lora", chunks=1, retried=0, fallback=0, seconds=0.1)])
        context = dict(schema_version=1, text="ollama run qwen3:4b")
        result = pool.execute(dict(action="tidy", text="用Olimp跑", context=context), time.monotonic() + 10)
        self.assertEqual([c.args[1]["action"] for c in pool.call.call_args_list], ["screen_fix", "tidy"])
        self.assertTrue(result["screen_fix"]["used"])
        pool.call = Mock(return_value=dict(text="原文。", variant="lora", chunks=1, retried=0, fallback=0, seconds=0.1))
        result = pool.execute(dict(action="tidy", text="原文", context=None), time.monotonic() + 10)
        self.assertEqual(pool.call.call_count, 1)
        self.assertNotIn("screen_fix", result)

    def test_cli_tidy_context_needs_text_argument(self):
        with patch.object(cli.sys, "argv", ["stt", "tidy", "--context-stdin"]), patch.object(cli, "ensure_server") as start, \
                self.assertRaises(SystemExit) as code:
            cli.main()
        self.assertEqual(code.exception.code, 2)
        start.assert_not_called()

    def test_screen_fix_skipped_without_pinyin(self):
        with patch.object(postprocess, "config", return_value=dict(postprocess=dict(SNAPSHOT, screen=False))):
            result = postprocess.Tidy().screen_fix("让齐潇发一下", "祁骁", "lora")
        self.assertEqual((result["text"], result["used"], result["reason"]), ("让齐潇发一下", False, "unavailable"))

    def test_tidy_worker_uses_mlx_environment(self):
        pool = engine.Engines()
        from ai_voice.command import runtime
        with patch.object(runtime, "config", return_value=dict(python="/py", workers=dict(tidy="/mlx", nano="/main"))), \
                patch.object(runtime.Path, "is_file", return_value=False), self.assertRaises(Failure) as error:
            pool.call("tidy", dict(action="warmup"), time.monotonic() + 1)
        self.assertIn("/mlx", str(error.exception))


class ScreenCheckTest(unittest.TestCase):
    """屏幕纠错的读音校验：只收读音相同或相近的改动"""

    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(0, str(ROOT / "scripts/research/postprocess"))
        import screen_fix
        cls.check = staticmethod(screen_fix.check)

    def test_keeps_sound_alike_changes(self):
        self.assertEqual(self.check("晚上让齐潇把文档发给鲍欣然。", "晚上让祁骁把文档发给鲍昕然。")[0], "晚上让祁骁把文档发给鲍昕然。")
        self.assertEqual(self.check("样式直接用tail wind写就行。", "样式直接用 Tailwind 写就行。")[0], "样式直接用 Tailwind 写就行。")
        self.assertEqual(self.check("本地先用Olimp跑。", "本地先用 Ollama 跑。")[0], "本地先用 Ollama 跑。")
        self.assertEqual(self.check("模型从Hugging Phase下载。", "模型从 Hugging Face 下载。")[0], "模型从 Hugging Face 下载。")

    def test_rejects_changes_that_sound_different(self):
        text, changes, rejected = self.check("晚上让齐潇把文档发给鲍欣然。", "晚上让晏紫把文档发给鲍昕然。")
        self.assertEqual((text, rejected), ("晚上让齐潇把文档发给鲍昕然。", 1))
        self.assertEqual(self.check("多余的分支先处理掉。", "多余的树枝先处理掉。")[0], "多余的分支先处理掉。")
        self.assertEqual(self.check("下周对比一下 Hero 和 Cold Body。", "下周对比一下 Hero 和 Cursor。")[0], "下周对比一下 Hero 和 Cold Body。")

    def test_rejects_copied_screen_or_answers(self):
        raw = "帮我总结一下这封邮件。"
        self.assertEqual(self.check(raw, "收件箱 · 部署方案确认\n各位好，关于推理服务的部署方案，整理如下：开发环境每人本机安装 Ollama。")[:2], (raw, []))


class GuardTest(unittest.TestCase):
    """整理结果删过头或写得过长时退回原文"""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("postprocess_guard", ROOT / "scripts/research/postprocess/guard.py")
        cls.guard = importlib.util.module_from_spec(spec)
        with patch.object(sys, "path", list(sys.path)):
            spec.loader.exec_module(cls.guard)

    def test_rejects_repeating_output(self):
        source = "有听过大石烂儿的人举一下手啊，还是不错的啊。"
        self.assertEqual(self.guard.guarded(source, source + "有听过大石烂儿的人，" * 40), source)

    def test_keeps_normal_output_and_lists(self):
        source = "今天要做三件事，首先回邮件，然后改方案，最后开会"
        output = "今天要做三件事：\n1. 回邮件\n2. 改方案\n3. 开会"
        self.assertEqual(self.guard.guarded(source, output), output)
        self.assertEqual(self.guard.guarded("嗯，好", "好。"), "好。")


if __name__ == "__main__":
    unittest.main()
