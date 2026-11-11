import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_voice import catalog
from ai_voice.command.check import Inspector, install
from ai_voice.command.runtime import Failure


def catalog_size(key):
    return sum(size for _, size, _ in catalog.FILES[key])


class CheckTest(unittest.TestCase):
    def caches(self, folder):
        return patch.dict('os.environ', dict(HF_HOME=str(Path(folder) / 'hf'), MODELSCOPE_CACHE=str(Path(folder) / 'ms')))

    def test_selected_model_ignores_unrelated_missing_files(self):
        check = Inspector('qwen')
        with tempfile.TemporaryDirectory() as folder, self.caches(folder):
            check.model('nano', ['nano'], None)
            self.assertEqual(check.checks, [])
            check.model('vad', ['qwen', 'nano', 'sherpa'], None)
            report = check.report()
        self.assertFalse(report['ok'])
        item = report['checks'][0]
        self.assertEqual((item['kind'], item['code'], item['required_for_default']), ('model', 'MODEL_FILES_MISSING', True))
        self.assertEqual(item['model']['missing_files'], ['model_quant.onnx', 'config.yaml', 'am.mvn'])
        self.assertEqual(report['missing'][0]['size_bytes'], catalog_size('vad'))
        self.assertEqual(report['download_bytes'], catalog_size('vad'))
        self.assertEqual(report['ready_models'], [])

    def test_wrong_size_counts_as_missing_and_partial_download_is_preferred(self):
        with tempfile.TemporaryDirectory() as folder, self.caches(folder):
            ms = Path(folder) / 'ms/models/mlx-community/Qwen3-ASR-0___6B-8bit'
            ms.mkdir(parents=True)
            (ms / 'preprocessor_config.json').write_bytes(b'x' * 330)
            (ms / 'config.json').write_bytes(b'short')
            check = Inspector('qwen')
            check.model('qwen', ['qwen'], None)
            model = check.checks[0]['model']
            self.assertEqual(model['expected_path'], str(ms))
            self.assertEqual(model['hub'], 'modelscope')
            self.assertIn('config.json', model['missing_files'])
            self.assertNotIn('preprocessor_config.json', model['missing_files'])
            self.assertEqual([source['hub'] for source in model['sources']], ['modelscope', 'huggingface'])
            # 用了环境变量时命令里带上，粘到别的终端也下到同一个地方
            self.assertTrue(check.checks[0]['hint'].startswith(f"MODELSCOPE_CACHE={Path(folder) / 'ms'} uvx modelscope download"))
            self.assertNotIn('preprocessor_config.json', check.checks[0]['hint'])

    def test_complete_huggingface_cache_is_ready(self):
        with tempfile.TemporaryDirectory() as folder, self.caches(folder):
            hf = Path(folder) / 'hf/hub/models--mlx-community--Qwen3-ASR-0.6B-8bit/snapshots/89e96d92ba34aca20b3e29fb10cc284097d1219f'
            hf.mkdir(parents=True)
            for name, size, _ in catalog.FILES['qwen']:
                with open(hf / name, 'wb') as file:
                    file.truncate(size)
            check = Inspector('qwen')
            check.model('qwen', ['qwen'], None)
            report = check.report()
            self.assertTrue(report['ok'])
            self.assertEqual(report['checks'][0]['model']['expected_path'], str(hf))
            self.assertEqual(catalog.path('qwen'), hf)
        self.assertEqual(report['ready_models'], ['qwen'])
        self.assertNotIn('hint', report['checks'][0])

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
            (base / 'mlx/bin/modelscope').touch()
            with patch('ai_voice.command.check.config', return_value=settings), \
                    patch('ai_voice.command.check.build_models', return_value=['qwen', 'nano', 'sherpa']), \
                    patch('ai_voice.command.check.find_ffmpeg', side_effect=Failure('缺少 FFmpeg')), \
                    patch('ai_voice.command.check.paths', return_value=(base, base, base)), \
                    patch('ai_voice.command.check.platform.system', return_value='Linux'), \
                    patch('ai_voice.command.check.platform.machine', return_value='x86_64'), \
                    patch('ai_voice.catalog.Path.home', return_value=base), \
                    patch.dict('os.environ', {}, clear=False) as env:
                for name in ['HF_HUB_CACHE', 'HUGGINGFACE_HUB_CACHE', 'HF_HOME', 'XDG_CACHE_HOME', 'MODELSCOPE_CACHE']:
                    env.pop(name, None)
                report = Inspector('all').run()
        failed = [item for item in report['checks'] if item['status'] == 'error']
        self.assertGreater(len(failed), 10)
        self.assertEqual([item['id'] for item in failed if not item.get('hint')], [])
        hints = {item['id']: item['hint'] for item in failed}
        self.assertIn('brew install ffmpeg', hints['ffmpeg'])
        self.assertEqual({item['kind'] for item in failed}, {'platform', 'dependency', 'ffmpeg', 'model'})
        # 魔搭在前；环境里没有 modelscope 命令时借 uvx 临时跑，不给一个不存在的路径
        self.assertEqual(hints['model.qwen'], f"{base / 'mlx/bin/modelscope'} download --model mlx-community/Qwen3-ASR-0.6B-8bit "
                                              'model.safetensors config.json vocab.json merges.txt preprocessor_config.json tokenizer_config.json')
        self.assertEqual(hints['model.vad'], 'uvx modelscope download --model iic/speech_fsmn_vad_zh-cn-16k-common-onnx '
                                             'model_quant.onnx config.yaml am.mvn')
        self.assertTrue(hints['model.sherpa'].startswith('uvx --from huggingface_hub hf download csukuangfj/'))
        self.assertTrue(hints['model.sherpa'].endswith('--revision 2365baeacb507f821a0c8120fcee3d484dba7a07'))
        self.assertEqual(report['ready_models'], [])
        self.assertEqual(report['download_bytes'], sum(catalog_size(key) for key in ['vad', 'qwen', 'nano', 'sherpa']))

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
