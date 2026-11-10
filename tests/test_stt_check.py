import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_voice.command.check import Inspector, install


class CheckTest(unittest.TestCase):
    def test_selected_model_ignores_unrelated_missing_files(self):
        check = Inspector('qwen')
        with tempfile.TemporaryDirectory() as folder:
            check.files('model.nano', Path(folder), ['missing'], ['nano'])
            self.assertEqual(check.checks, [])
            check.files('model.vad', Path(folder), ['model.pt'], ['qwen', 'nano', 'sherpa'])
            report = check.report()
            self.assertFalse(report['ok'])
            self.assertEqual(report['checks'][0]['details']['missing_files'], ['model.pt'])
            self.assertEqual(report['checks'][0]['code'], 'MODEL_FILES_MISSING')

    def test_empty_model_is_reported_without_writing(self):
        check = Inspector('qwen')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'model.pt'
            path.touch()
            check.files('model.qwen', Path(folder), ['model.pt'], ['qwen'])
            self.assertFalse(check.report()['ok'])
            self.assertEqual(path.stat().st_size, 0)
            path.write_bytes(b'weights')
            check = Inspector('qwen')
            check.files('model.qwen', Path(folder), ['model.pt'], ['qwen'])
            self.assertTrue(check.report()['ok'])

    def test_broken_python_and_timeout_are_structured(self):
        for error in [FileNotFoundError('missing'), subprocess.TimeoutExpired('python', 5)]:
            check = Inspector('qwen')
            with patch('ai_voice.command.check.subprocess.run', side_effect=error):
                check.environment('python.mlx', '/missing/python', {'mlx': ['qwen']})
            self.assertFalse(check.report()['ok'])
            self.assertEqual([item['code'] for item in check.checks],
                             ['PYTHON_UNAVAILABLE', 'DEPENDENCY_UNCHECKED'])

    def test_dependency_absence_is_structured_and_does_not_import_it(self):
        check = Inspector('qwen')
        check.environment('python.mlx', sys.executable, {'json': ['qwen'], 'stt_missing_test_dependency': ['qwen']})
        items = {item['id']: item for item in check.checks}
        self.assertEqual(items['python.mlx.json']['status'], 'ok')
        self.assertEqual(items['python.mlx.stt_missing_test_dependency']['code'], 'DEPENDENCY_MISSING')
        json.dumps(check.report())

    def test_hint_is_only_on_failures_and_main_env_adds_just_the_missing_package(self):
        check = Inspector('all')
        check.environment('python.main', sys.executable, {'json': ['qwen'], 'opencc_absent_x': ['qwen']})
        items = {item['id']: item for item in check.checks}
        self.assertNotIn('hint', items['python.main'])
        self.assertNotIn('hint', items['python.main.json'])
        self.assertEqual(items['python.main.opencc_absent_x']['hint'],
                         f'uv pip install --python {sys.executable} opencc-absent-x')
        self.assertEqual(install('python.main', '/env/bin/python', 'opencc'),
                         'uv pip install --python /env/bin/python opencc-python-reimplemented')
        self.assertIn('-r configs/stt-ui-requirements.txt', install('python.mlx', '/env/bin/python', 'mlx_audio'))

    def test_every_failure_says_how_to_fix_it(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            settings = dict(python=str(base / 'none/bin/python'), mlx_python=str(base / 'mlx/bin/python'), ffmpeg=str(base / 'ffmpeg'))
            with patch('ai_voice.command.check.config', return_value=settings), \
                    patch('ai_voice.command.check.paths', return_value=(base, base, base)), \
                    patch('ai_voice.command.check.platform.system', return_value='Linux'), \
                    patch('ai_voice.command.check.platform.machine', return_value='x86_64'), \
                    patch('ai_voice.command.check.Path.home', return_value=base):
                report = Inspector('all').run()
        failed = [item for item in report['checks'] if item['status'] == 'error']
        self.assertGreater(len(failed), 10)
        self.assertEqual([item['id'] for item in failed if not item.get('hint')], [])
        hints = {item['id']: item['hint'] for item in failed}
        self.assertIn('brew install ffmpeg', hints['ffmpeg'])
        self.assertEqual(hints['model.qwen'], f"{base / 'mlx/bin/hf'} download mlx-community/Qwen3-ASR-0.6B-8bit "
                                              '--revision 89e96d92ba34aca20b3e29fb10cc284097d1219f')
        self.assertEqual(hints['model.vad'], f"{base / 'none/bin/modelscope'} download --model iic/speech_fsmn_vad_zh-cn-16k-common-pytorch")

    def test_missing_build_config_says_rebuild(self):
        with patch('ai_voice.command.check.config', side_effect=ImportError('x')):
            report = Inspector('all').run()
        self.assertIn('build-stt.py', report['checks'][0]['hint'])


if __name__ == '__main__':
    unittest.main()
