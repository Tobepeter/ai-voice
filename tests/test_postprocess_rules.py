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

    def test_period_removes_only_paragraph_end(self):
        self.assertEqual(rules.period("我到了。"), "我到了")
        self.assertEqual(rules.period("先这样。我到了。\n\n下一段。"), "先这样。我到了\n\n下一段")

    def test_apply_runs_in_order_and_reports_changes(self):
        text, changed = rules.apply("用EXA，E X A 搜啊", ["exa"])
        self.assertEqual(text, "用 exa 搜呀")
        self.assertEqual(changed, ["spelled", "dictionary", "particle", "spacing"])
        text, changed = rules.apply("推到github上啊", ["GitHub"], enabled=("dictionary", "spacing"))
        self.assertEqual((text, changed), ("推到 GitHub 上啊", ["dictionary", "spacing"]))
        self.assertEqual(rules.apply("我到了。", enabled=("period",)), ("我到了", ["period"]))


if __name__ == "__main__":
    unittest.main()
