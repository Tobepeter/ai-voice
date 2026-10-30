import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
try:
    from fair_stt_report import score, tokens
except ModuleNotFoundError as error:
    if error.name in {"cn2an", "opencc"}:
        raise unittest.SkipTest("Install the benchmark extra to run evaluation normalization tests") from error
    raise


class FairMetricsTest(unittest.TestCase):
    def test_format_equivalence_but_preserve_semantic_errors(self):
        self.assertEqual(score("九零後的福利是120元", "90后的福利是一百二十元。", "zh")[0], 0)
        self.assertEqual(score("市价一万亿美金", "市价1万亿美金", "zh")[0], 0)
        self.assertGreater(score("不能支付120元", "能支付1200元", "zh")[0], 0)

    def test_mixed_words_and_chinese_characters(self):
        self.assertEqual(tokens("我的 GitHub project", "mixed"), ["我", "的", "github", "project"])
        self.assertEqual(score("我的 GitHub project", "我的 GitHub projects", "mixed"), (1, 4))
        self.assertEqual(score("Don't stop", "don’t stop.", "en"), (0, 2))


if __name__ == "__main__":
    unittest.main()
