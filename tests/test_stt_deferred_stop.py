import contextlib
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ai_voice.command import cli, server
from ai_voice.command.runtime import Failure


class DeferredStopTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.daemon = server.Server(str(Path(self.folder.name) / 'daemon.sock'))
        self.addCleanup(self.daemon.server_close)
        self.daemon.event = Mock()
        config = patch.object(server, 'config', return_value={'build': 'test'})
        config.start()
        self.addCleanup(config.stop)

    def call(self, action, **kwargs):
        return self.daemon.dispatch(dict(action=action, model='qwen', protocol=1, **kwargs))

    def start_task(self, action='warmup', failure=None):
        entered, self.release = threading.Event(), threading.Event()
        self.results, self.errors = [], []

        def execute(*args):
            entered.set()
            if not self.release.wait(5):
                raise RuntimeError('test did not release task')
            if failure:
                raise failure
            return {'text': 'result', 'already_ready': False}

        self.daemon.engines.execute = Mock(side_effect=execute)

        def run():
            try:
                self.results.append(self.call(action, **({'idle_timeout_seconds': 30} if action == 'warmup' else {})))
            except Exception as error:
                self.errors.append(error)

        self.thread = threading.Thread(target=run)
        self.thread.start()
        self.addCleanup(self.complete)
        self.assertTrue(entered.wait(1))

    def complete(self):
        self.release.set()
        self.thread.join(2)
        self.assertFalse(self.thread.is_alive())

    def test_stop_during_warmup_is_deferred_idempotent_and_observable(self):
        self.start_task()
        for _ in range(2):
            result = self.call('stop')
            self.assertTrue(result['deferred'])
            self.assertFalse(result['stopped'])
        state = self.daemon.snapshot()
        self.assertEqual(state['state'], 'warming')
        self.assertTrue(state['stop_after_task'])
        self.assertEqual(state['pending_idle_timeout_seconds'], 30)
        self.assertFalse(self.daemon.stopping.is_set())
        self.complete()
        self.assertFalse(self.errors)
        self.assertTrue(self.daemon.stopping.is_set())
        self.assertFalse(self.results[0]['ready'])
        self.assertEqual(self.results[0]['state'], 'stopping')

    def test_same_model_warmup_cancels_stop_and_latest_explicit_timeout_wins(self):
        self.start_task()
        original_id = self.daemon.snapshot()['task']['id']
        self.call('stop')
        result = self.call('warmup', idle_timeout_seconds=-1)
        self.assertTrue(result['stop_cancelled'])
        self.assertFalse(result['ready'])
        self.assertEqual(result['state'], 'warming')
        self.assertEqual(result['task_id'], original_id)
        self.assertEqual(self.call('warmup')['pending_idle_timeout_seconds'], -1)
        self.call('warmup', idle_timeout_seconds=60)
        self.complete()
        self.assertFalse(self.errors)
        self.daemon.engines.execute.assert_called_once()
        self.assertTrue(self.results[0]['ready'])
        self.assertEqual(self.results[0]['idle_timeout_seconds'], 60)
        self.assertFalse(self.daemon.stopping.is_set())
        self.assertFalse(self.daemon.snapshot()['stop_after_task'])
        self.assertGreater(self.daemon.snapshot()['idle_remaining_seconds'], 59)

    def test_stop_after_cancellation_wins_and_shutdown_cannot_be_revived(self):
        self.start_task()
        self.call('stop')
        self.call('warmup')
        self.call('stop')
        self.complete()
        with self.assertRaises(Failure) as error:
            self.call('warmup')
        self.assertEqual(error.exception.code, 3)
        self.assertTrue(self.daemon.stopping.is_set())

    def test_rejected_requests_do_not_clear_pending_stop(self):
        self.start_task()
        self.call('stop')
        for payload in [dict(action='warmup', model='nano'),
                        dict(action='transcribe', model='qwen'),
                        dict(action='warmup', model='qwen', idle_timeout_seconds=0)]:
            with self.subTest(payload=payload), self.assertRaises(Failure):
                self.daemon.dispatch(dict(protocol=1, **payload))
            self.assertTrue(self.daemon.snapshot()['stop_after_task'])
        self.complete()
        self.assertTrue(self.daemon.stopping.is_set())

    def test_transcribe_completes_with_result_before_stopping(self):
        self.start_task(action='transcribe')
        self.assertTrue(self.call('stop')['deferred'])
        self.assertEqual(self.daemon.snapshot()['state'], 'transcribing')
        with self.assertRaises(Failure):
            self.call('warmup')
        self.complete()
        self.assertEqual(self.results[0]['text'], 'result')
        self.assertTrue(self.daemon.stopping.is_set())

    def test_failed_task_still_honors_stop_and_does_not_apply_timeout(self):
        self.start_task(failure=Failure('model timed out', 4))
        self.call('stop')
        self.complete()
        self.assertEqual(self.errors[0].code, 4)
        self.assertTrue(self.daemon.stopping.is_set())
        self.assertEqual(self.daemon.idle_timeout, 900)
        self.assertIsNone(self.daemon.snapshot()['pending_idle_timeout_seconds'])

    def test_cli_deferred_stop_returns_json_without_waiting_or_claiming_stopped(self):
        result = dict(accepted=True, stopped=False, deferred=True, state='warming', message='任务结束后退出')
        output = io.StringIO()
        with patch('sys.argv', ['stt', 'stop', '--json']), patch.object(cli, 'probe', return_value={'state': 'warming'}), \
                patch.object(cli, 'request', return_value=result), patch.object(cli.time, 'sleep') as sleep, \
                contextlib.redirect_stdout(output):
            cli.main()
        self.assertFalse(json.loads(output.getvalue())['stopped'])
        sleep.assert_not_called()

    def test_cli_coalesced_warmup_does_not_claim_ready(self):
        output = io.StringIO()
        with patch('sys.argv', ['stt', 'warmup']), patch.object(cli, 'ensure_server'), \
                patch.object(cli, 'request', return_value={'state': 'warming', 'ready': False, 'message': '仍在预热'}), \
                contextlib.redirect_stdout(output):
            cli.main()
        self.assertIn('仍在预热', output.getvalue())
        self.assertNotIn('已就绪', output.getvalue())


if __name__ == '__main__':
    unittest.main()
