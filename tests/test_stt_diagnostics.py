import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_voice.command import diagnostics, server
from ai_voice.command.runtime import Failure


class DiagnosticsTest(unittest.TestCase):
    def test_not_running_is_json_state_without_starting(self):
        with patch.object(diagnostics, 'probe', return_value=None):
            value = diagnostics.status()
        self.assertTrue(value['ok'])
        self.assertFalse(value['running'])
        self.assertEqual(value['state'], 'not_running')
        with patch.object(diagnostics, 'probe', side_effect=TimeoutError('timeout')):
            value = diagnostics.status()
        self.assertFalse(value['ok'])
        self.assertIsNone(value['running'])
        self.assertEqual(value['state'], 'unreachable')

    def test_log_tail_is_bounded_and_missing_is_not_error(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            with patch.object(diagnostics, 'paths', return_value=(base, base, base)):
                self.assertFalse(diagnostics.logs()['exists'])
                (base / 'daemon.log').write_bytes(b'x' * 300000 + b'\nfirst\nsecond\nlast\n')
                value = diagnostics.logs(2)
                self.assertEqual(value['lines'], ['second', 'last'])
                self.assertTrue(value['truncated'])

    def test_warming_stage_failure_and_recovery_are_observable(self):
        entered, release = threading.Event(), threading.Event()
        with tempfile.TemporaryDirectory() as folder, patch.object(server, 'config', return_value={'build': 'test'}):
            with server.Server(str(Path(folder) / 'daemon.sock')) as daemon:
                def execute(*args):
                    daemon.engines.progress('model_warmup')
                    entered.set()
                    release.wait(2)
                    raise Failure('missing dependency')
                daemon.engines.execute = execute
                def work():
                    try:
                        daemon.dispatch(dict(action='warmup', model='qwen', protocol=1))
                    except Failure:
                        pass
                thread = threading.Thread(target=work)
                thread.start()
                self.assertTrue(entered.wait(1))
                try:
                    value = daemon.dispatch(dict(action='status', protocol=1))
                    self.assertEqual(value['state'], 'warming')
                    self.assertEqual(value['task']['stage'], 'model_warmup')
                    identity = value['task']['id']
                    self.assertTrue(value['busy'])
                    self.assertIsNone(value['idle_remaining_seconds'])
                finally:
                    release.set()
                    thread.join()
                value = daemon.snapshot()
                self.assertEqual(value['state'], 'idle')
                self.assertIsNone(value['task'])
                self.assertEqual(value['last_task']['id'], identity)
                self.assertFalse(value['last_task']['ok'])
                self.assertEqual(value['last_task']['message'], 'missing dependency')
                daemon.engines.execute = lambda *args: {'text': 'hello'}
                result = daemon.dispatch(dict(action='transcribe', model='qwen', protocol=1))
                self.assertEqual(daemon.snapshot()['last_task']['id'], result['task_id'])
                self.assertTrue(daemon.snapshot()['last_task']['ok'])


if __name__ == '__main__':
    unittest.main()
