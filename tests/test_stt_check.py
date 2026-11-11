import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_voice.command.check import Inspector, install
from ai_voice.command.runtime import Failure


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
            main, mlx = str(base / 'none/bin/python'), str(base / 'mlx/bin/python')
            settings = dict(python=mlx, workers=dict(qwen=mlx, tidy=mlx, nano=main, sherpa=main))
            (base / 'mlx/bin').mkdir(parents=True)
            (base / 'mlx/bin/hf').touch()
            with patch('ai_voice.command.check.config', return_value=settings), \
                    patch('ai_voice.command.check.build_models', return_value=['qwen', 'nano', 'sherpa']), \
                    patch('ai_voice.command.check.find_ffmpeg', side_effect=Failure('缺少 FFmpeg')), \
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
        # 环境里没有 modelscope 命令时借 uvx 临时跑，不给一个不存在的路径
        self.assertEqual(hints['model.vad'], 'uvx modelscope download --model iic/speech_fsmn_vad_zh-cn-16k-common-onnx')

    def test_model_missing_from_build_is_reported_not_checked(self):
        # 只查 nano，构建里却没有：只报这一条，不去查 Qwen 的环境、模型和 FFmpeg
        settings = dict(python='/missing/python', workers=dict(qwen='/missing/python'))
        with patch('ai_voice.command.check.config', return_value=settings), \
                patch('ai_voice.command.check.build_models', return_value=['qwen']):
            report = Inspector('nano').run()
        self.assertEqual([(item['id'], item['code']) for item in report['checks']], [('build.nano', 'MODEL_NOT_IN_BUILD')])
        self.assertIn('--dev --models qwen,nano', report['checks'][0]['hint'])

    def test_bundle_skips_python_environment_checks(self):
        with patch('ai_voice.command.check.config', return_value=dict(build='x', models=['qwen'])), \
                patch('ai_voice.command.check.build_models', return_value=['qwen']), \
                patch('ai_voice.command.check.bundled', return_value=True), \
                patch.object(Inspector, 'environment') as environment:
            report = Inspector('all').run()
        environment.assert_not_called()
        self.assertEqual(next(item for item in report['checks'] if item['id'] == 'runtime')['status'], 'ok')
        self.assertTrue(report['checks'][-1]['id'].startswith('cache.'))

    def test_missing_build_config_says_rebuild(self):
        with patch('ai_voice.command.check.config', side_effect=ImportError('x')):
            report = Inspector('all').run()
        self.assertIn('build-stt.py', report['checks'][0]['hint'])


spec = importlib.util.spec_from_file_location('build_stt', Path(__file__).resolve().parents[1] / 'scripts/build-stt.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class BuildPreflightTest(unittest.TestCase):
    def test_empty_checkout_lists_everything_at_once(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(build, 'ROOT', Path(folder)), \
                patch.object(build.shutil, 'which', return_value=None):
            base = Path(folder)
            problems = build.preflight(base / 'a/python', base / 'b/python', None, ['nano'])
            only_qwen = build.preflight(base / 'a/python', base / 'b/python', None)
        # 默认只带 Qwen，不要求主环境
        self.assertNotIn('uv sync --locked', build.describe(only_qwen))
        self.assertEqual(problems[0], ('缺少 uv', 'brew install uv'))
        text = build.describe(problems)
        for part in ('brew install ffmpeg', 'uv sync --locked', '-r configs/stt-ui-requirements.txt', 'download_materials.py'):
            self.assertIn(part, text)

    def test_missing_modules_use_the_same_fix_as_stt_check_and_merge(self):
        python, mlx = Path(sys.executable), Path(sys.executable)
        with tempfile.TemporaryDirectory() as folder, patch.object(build, 'ROOT', Path(folder)), \
                patch.object(build, 'WARMUP', 'w.wav'), patch.object(build, 'probe', side_effect=[['opencc'], ['mlx', 'mlx_audio']]), \
                patch.object(build.shutil, 'which', return_value='/bin/uv'):
            (Path(folder) / 'w.wav').touch()
            problems = build.preflight(python, mlx, '/bin/ffmpeg', ['sherpa'])
        self.assertEqual(problems[0][1], install('python.main', python, 'opencc'))
        self.assertEqual(problems[1][1], problems[2][1])
        self.assertEqual(build.describe(problems).count('stt-ui-requirements'), 1)

    def test_probe_reports_missing_and_broken_interpreter(self):
        self.assertEqual(build.probe(sys.executable, ['json', 'stt_missing_test_dependency']), ['stt_missing_test_dependency'])
        self.assertEqual(build.probe(sys.executable, ['json']), [])
        with tempfile.TemporaryDirectory() as folder:
            broken = Path(folder) / 'python'
            broken.write_text('#!/bin/sh\necho boom >&2\nexit 3\n')
            broken.chmod(0o755)
            with self.assertRaises(OSError):
                build.probe(broken, ['json'])


if __name__ == '__main__':
    unittest.main()
