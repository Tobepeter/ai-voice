import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_voice.command.check import Inspector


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


if __name__ == '__main__':
    unittest.main()
