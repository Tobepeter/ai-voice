import ast
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from ai_voice.command import engine, runtime

spec = importlib.util.spec_from_file_location('build_stt', Path(__file__).resolve().parents[1] / 'scripts/build-stt.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class ReviewFixTest(unittest.TestCase):
    def test_large_write_times_out_and_reaps_unresponsive_worker(self):
        process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(2)'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
        pool = engine.Engines()
        pool.workers['qwen'] = process
        started = time.monotonic()
        try:
            with self.assertRaises(runtime.Failure) as caught:
                pool.call('qwen', {'action': 'recognize', 'hotwords': ['x' * 1024 * 1024]}, started + .15)
            self.assertEqual(caught.exception.code, 4)
            self.assertIn('发送', str(caught.exception))
            self.assertLess(time.monotonic() - started, 1)
            self.assertIsNotNone(process.poll())
            self.assertNotIn('qwen', pool.workers)
        finally:
            pool.close()

    def test_partial_writes_and_backpressure_preserve_complete_request(self):
        script = ('import sys,json; r=json.loads(sys.stdin.readline()); '
                  'print(json.dumps(dict(ok=True,result=dict(text=r["text"]))),flush=True); '
                  'sys.stdin.read()')
        process = subprocess.Popen([sys.executable, '-c', script], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, bufsize=0)
        pool = engine.Engines()
        pool.workers['qwen'] = process
        write = os.write
        calls = 0
        def partial(fd, data):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise BlockingIOError()
            return write(fd, data[:4096])
        text = '预热测试' * 10000
        try:
            with patch.object(engine.os, 'write', side_effect=partial):
                result = pool.call('qwen', {'action': 'recognize', 'text': text}, time.monotonic() + 5)
            self.assertEqual(result['text'], text)
            self.assertGreater(calls, 2)
        finally:
            pool.close()

    def test_oversize_request_rejected_before_worker_creation(self):
        with patch.object(engine.subprocess, 'Popen') as spawn:
            with self.assertRaisesRegex(runtime.Failure, '请求过大'):
                engine.Engines().call('qwen', {'text': 'x' * runtime.MAX_MESSAGE}, time.monotonic() + 5)
            spawn.assert_not_called()

    def test_identity_covers_settings_recipe_and_payload(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / 'package'
            package.mkdir()
            source = package / 'main.py'
            source.write_text('print(1)')
            recipe = Path(folder) / 'build.py'
            recipe.write_text('recipe-v1')
            settings = dict(python='/a/python', mlx_python='/a/mlx', ffmpeg='/a/ffmpeg')
            identity = builder.build_id(package, settings, recipe)
            self.assertEqual(identity, builder.build_id(package, dict(reversed(list(settings.items()))), recipe))
            for key in settings:
                self.assertNotEqual(identity, builder.build_id(package, dict(settings, **{key: '/b/tool'}), recipe))
            recipe.write_text('recipe-v2')
            self.assertNotEqual(identity, builder.build_id(package, settings, recipe))
            recipe.write_text('recipe-v1')
            source.write_text('print(2)')
            self.assertNotEqual(identity, builder.build_id(package, settings, recipe))

    def test_rebuild_with_new_ffmpeg_changes_archive_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            root = (Path(folder) / 'project').resolve()
            home = (Path(folder) / 'home').resolve()
            home.mkdir()
            for name in ['.venv/bin/python', '.temp/playground/mlx-stt/.venv/bin/python']:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(sys.executable)
            path = root / 'src/ai_voice/command/__init__.py'
            path.parent.mkdir(parents=True)
            path.touch()
            path = root / 'data/input/zh-clean-001.wav'
            path.parent.mkdir(parents=True)
            path.write_bytes(b'build-fixture')
            settings = []
            for ffmpeg in ['/a/ffmpeg', '/b/ffmpeg']:
                with patch.object(builder, 'ROOT', root), patch.object(Path, 'home', return_value=home), \
                     patch.object(builder.shutil, 'which', return_value=ffmpeg), \
                     patch.object(builder.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
                    run.return_value.returncode = 0
                    builder.main(['--dev'])
                with zipfile.ZipFile(root / 'dist/stt') as archive:
                    source = archive.read('ai_voice/command/build_config.py').decode()
                    settings.append(ast.literal_eval(source.split('=', 1)[1].strip()))
            self.assertNotEqual(settings[0]['build'], settings[1]['build'])
            self.assertEqual(settings[1]['ffmpeg'], '/b/ffmpeg')
            # 开发版不再占用 ~/.local/bin/stt，那里留给独立版
            self.assertFalse((home / '.local/bin/stt').exists())


if __name__ == '__main__':
    unittest.main()
