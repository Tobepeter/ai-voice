import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/research/postprocess"))
import rules


class RulesTest(unittest.TestCase):
    def test_spelled_word_merges_only_when_letters_match(self):
        self.assertEqual(rules.spelled("用 Claude，C L A U D E 写代码"), "用 Claude 写代码")
        self.assertEqual(rules.spelled("Claude C-L-A-U-D-E"), "Claude")
        self.assertEqual(rules.spelled("用 Claude，A B 两个方案都试"), "用 Claude，A B 两个方案都试")

    def test_dictionary_uses_dictionary_spelling(self):
        words = ["exa", "GitHub"]
        self.assertEqual(rules.dictionary("用 E X A 搜一下", words), "用 exa 搜一下")
        self.assertEqual(rules.dictionary("用EXA搜", words), "用exa搜")
        self.assertEqual(rules.dictionary("推到 github 上", words), "推到 GitHub 上")
        self.assertEqual(rules.dictionary("CPU 和 API 都正常", words), "CPU 和 API 都正常")
        self.assertEqual(rules.dictionary("A B 两个方案", words), "A B 两个方案")
        self.assertEqual(rules.dictionary("hexagon 不受影响", words), "hexagon 不受影响")

    def test_particle_changes_only_sentence_final(self):
        self.assertEqual(rules.particle("好啊。"), "好呀。")
        self.assertEqual(rules.particle("是啊，我也这么想"), "是呀，我也这么想")
        self.assertEqual(rules.particle("走啊"), "走呀")
        self.assertEqual(rules.particle("啊，原来是你"), "啊，原来是你")
        self.assertEqual(rules.particle("啊？什么"), "啊？什么")
        self.assertEqual(rules.particle("走啦"), "走啦")

    def test_spacing_between_chinese_and_latin(self):
        self.assertEqual(rules.spacing("用Claude写代码"), "用 Claude 写代码")
        self.assertEqual(rules.spacing("改成v2版本"), "改成 v2 版本")
        self.assertEqual(rules.spacing("30秒后"), "30秒后")
        self.assertEqual(rules.spacing("用 Claude 写"), "用 Claude 写")

    def test_numbers_convert_only_certain_cases(self):
        self.assertEqual(rules.itn.convert("从零点三拉到零点四，涨了百分之二十三"), "从0.3拉到0.4，涨了23%")
        self.assertEqual(rules.itn.convert("二零二六年十一月三号下午三点十五分"), "2026年11月3号下午3:15")
        self.assertEqual(rules.itn.convert("三千五百块，二十个人"), "3500块，20个人")
        self.assertEqual(rules.itn.convert("暴跌到零点零点一了"), "暴跌到零点零点一了")
        self.assertEqual(rules.itn.convert("三个人说了一两句，十分认真"), "三个人说了一两句，十分认真")
        self.assertEqual(rules.itn.convert("七八十岁，十拿九稳"), "七八十岁，十拿九稳")
        self.assertEqual(rules.itn.convert("三个人", min_value=1), "3个人")

    def test_exclaim_becomes_comma(self):
        self.assertEqual(rules.exclaim("好的！我马上看"), "好的，我马上看")
        self.assertEqual(rules.exclaim("太好了！\n下一段！"), "太好了。\n下一段。")
        self.assertEqual(rules.exclaim("真的吗！？对！，就是"), "真的吗？对，就是")

    def test_period_removes_only_paragraph_end(self):
        self.assertEqual(rules.period("我到了。"), "我到了")
        self.assertEqual(rules.period("先这样。我到了。\n\n下一段。"), "先这样。我到了\n\n下一段")

    def test_letters_joins_three_or_more(self):
        self.assertEqual(rules.letters("我用 H T M L 写"), "我用 html 写")
        self.assertEqual(rules.letters("我用 H T M L 写", ["HTML"]), "我用 HTML 写")
        self.assertEqual(rules.letters("我用 H T M L 写", case="upper"), "我用 HTML 写")
        self.assertEqual(rules.letters("A B 两个方案"), "A B 两个方案")

    def test_replace_interjection_and_punct(self):
        self.assertEqual(rules.replace("卧槽，好用", {"卧槽": ""}), "，好用")
        self.assertEqual(rules.interjection("啊，原来是这样。呃，好吧", ["啊", "呃"]), "原来是这样。好吧")
        self.assertEqual(rules.interjection("啊？你说什么", ["啊"]), "啊？你说什么")
        self.assertEqual(rules.punct("，好，，他说,明天?"), "好，他说，明天？")
        self.assertEqual(rules.punct("版本 1.5，config.json"), "版本 1.5，config.json")
        self.assertEqual(rules.spacing("用 Claude 写", "remove"), "用Claude写")

    def test_apply_runs_in_order_and_reports_changes(self):
        text, changed = rules.apply("用EXA，E X A 搜啊。", ["exa"])
        self.assertEqual(text, "用 exa 搜呀")
        self.assertEqual(changed, ["english", "format"])
        config = dict(rules.load_config(), enabled=["english"])
        self.assertEqual(rules.apply("推到github上啊。", ["GitHub"], config), ("推到GitHub上啊。", ["english"]))
        config = dict(rules.load_config(), enabled=["numbers", "format"])
        self.assertEqual(rules.apply("推到github上啊，涨了百分之二十。", [], config), ("推到 github 上呀，涨了20%", ["numbers", "format"]))

    def test_cases_file_all_pass(self):
        import subprocess
        done = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "scripts/research/postprocess/rules_eval.py")],
                              cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
