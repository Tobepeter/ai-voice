"""不需要后台和模型的单元测试：cd snd && .venv/bin/python -m unittest tests.test_snd"""
import os
import tempfile
import unittest

from snd import clean, client, engine

DAY = 86400


class ChineseRequest(unittest.TestCase):
    def test_blocks_chinese_text(self):
        self.assertEqual(client.chinese_request(['make', '下雨声', '-o', 'x.wav']), '下雨声')
        self.assertEqual(client.chinese_request(['match', 'x.wav', '狗叫']), '狗叫')
        self.assertEqual(client.chinese_request(['build', 'x', '--part=木门']), '木门')

    def test_allows_paths_and_other_commands(self):
        self.assertIsNone(client.chinese_request(['make', 'rain', '-o', '下雨.wav']))
        self.assertIsNone(client.chinese_request(['make', 'rain', '--out=结果.json']))
        self.assertIsNone(client.chinese_request(['describe', '狗.wav']))
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, '狗.wav')
            open(f, 'w').close()
            self.assertIsNone(client.chinese_request(['match', f, 'a dog barking']))


class CleanPlan(unittest.TestCase):
    def test_old_files_go(self):
        now = 100 * DAY
        files = [(now - 8 * DAY, 10, 'old'), (now - 1 * DAY, 10, 'new')]
        self.assertEqual(clean.plan(files, days=7, max_gb=1, now=now), ['old'])

    def test_size_cap_drops_least_recent(self):
        now = 100 * DAY
        gb = 1024 ** 3
        files = [(now - 3 * DAY, gb, 'a'), (now - 2 * DAY, gb, 'b'), (now - 1 * DAY, gb, 'c')]
        self.assertEqual(clean.plan(files, days=7, max_gb=2, now=now), ['a'])

    def test_everything(self):
        self.assertEqual(clean.plan([(0, 1, 'a'), (1, 1, 'b')], everything=True), ['a', 'b'])


class Rename(unittest.TestCase):
    def test_commands_only(self):
        self.assertEqual(engine.rename('usage: earshot make [-h]'), 'usage: snd make [-h]')
        self.assertEqual(engine.rename('earshot describe: error: x'), 'snd describe: error: x')
        self.assertEqual(engine.rename('run earshot doctor --fetch'), 'run snd doctor --fetch')
        self.assertEqual(engine.rename('earshot: the "x" command'), 'snd: the "x" command')

    def test_leaves_paths_and_prose(self):
        for s in ('~/.cache/earshot/hf', '/a/earshot make/x.wav', 'earshot makes no fax', 'earshot 1.0.0'):
            self.assertEqual(engine.rename(s), s)


if __name__ == '__main__':
    unittest.main()
