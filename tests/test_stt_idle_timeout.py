import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ai_voice.command import cli, server
from ai_voice.command.runtime import Failure


class IdleTimeoutTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.daemon = server.Server(str(Path(self.folder.name) / 'daemon.sock'))
        self.addCleanup(self.daemon.server_close)
        self.daemon.engines.execute = Mock(side_effect=lambda *args: {'already_ready': True})
        self.daemon.event = Mock()
        self.daemon.used = dict(asr=0, tidy=0)
        self.config = patch.object(server, 'config', return_value={'build': 'test'})
        self.config.start()
        self.addCleanup(self.config.stop)

    def warmup(self, **extra):
        return self.daemon.dispatch(dict(action='warmup', model='qwen', protocol=1, **extra))

    def test_default_timeout_and_status_does_not_extend_it(self):
        self.daemon.used = dict(asr=100, tidy=100)
        with patch.object(server.time, 'monotonic', return_value=150):
            value = self.daemon.dispatch(dict(action='status', protocol=1))
        self.assertEqual(value['idle_timeout_seconds'], 900)
        self.assertEqual(value['idle_remaining_seconds'], 850)
        self.assertEqual(self.daemon.used, dict(asr=100, tidy=100))

    def test_repeated_warmup_updates_and_resets_from_completion(self):
        with patch.object(server.time, 'monotonic', return_value=100):
            self.warmup(idle_timeout_seconds=60)
        with patch.object(server.time, 'monotonic', return_value=150):
            value = self.warmup(idle_timeout_seconds=120)
            self.assertTrue(value['already_ready'])
            self.assertEqual(value['idle_timeout_seconds'], 120)
            self.assertEqual(self.daemon.snapshot()['idle_remaining_seconds'], 120)
        with patch.object(server.time, 'monotonic', return_value=260):
            self.daemon.expire_if_idle()
            self.assertFalse(self.daemon.stopping.is_set())
        with patch.object(server.time, 'monotonic', return_value=270):
            self.daemon.expire_if_idle()
            self.assertTrue(self.daemon.stopping.is_set())

    def test_omitted_timeout_and_transcribe_keep_policy_and_reset_timer(self):
        self.warmup(idle_timeout_seconds=60)
        with patch.object(server.time, 'monotonic', return_value=100):
            self.assertEqual(self.warmup()['idle_timeout_seconds'], 60)
        with patch.object(server.time, 'monotonic', return_value=150):
            self.daemon.dispatch(dict(action='transcribe', model='qwen', protocol=1))
            self.assertEqual(self.daemon.snapshot()['idle_remaining_seconds'], 60)
            self.assertEqual(self.daemon.idle_timeout, 60)

    def test_infinite_timeout_can_be_restored_and_stop_still_works(self):
        self.warmup(idle_timeout_seconds=-1)
        self.assertEqual(self.warmup()['idle_timeout_seconds'], -1)
        self.daemon.used = dict(asr=0, tidy=0)
        with patch.object(server.time, 'monotonic', return_value=10**8):
            self.daemon.expire_if_idle()
            self.assertFalse(self.daemon.stopping.is_set())
            self.assertIsNone(self.daemon.snapshot()['idle_remaining_seconds'])
            self.warmup(idle_timeout_seconds=10)
            self.assertEqual(self.daemon.snapshot()['idle_remaining_seconds'], 10)
        self.warmup(idle_timeout_seconds=-1)
        self.assertEqual(self.daemon.dispatch(dict(action='stop', protocol=1))['state'], 'stopping')
        self.assertTrue(self.daemon.stopping.is_set())

    def test_busy_request_does_not_change_policy_and_cannot_expire(self):
        self.daemon.used = dict(asr=0, tidy=0)
        with self.daemon.busy:
            with self.assertRaises(Failure) as error:
                self.warmup(idle_timeout_seconds=-1)
            self.assertEqual(error.exception.code, 3)
            with patch.object(server.time, 'monotonic', return_value=1000):
                self.daemon.expire_if_idle()
            self.assertFalse(self.daemon.stopping.is_set())
        self.assertEqual(self.daemon.idle_timeout, 900)
        self.assertEqual(self.daemon.used, dict(asr=0, tidy=0))

    def test_failed_warmup_keeps_previous_policy(self):
        self.warmup(idle_timeout_seconds=60)
        self.daemon.engines.execute.side_effect = Failure('model failed')
        with self.assertRaises(Failure):
            self.warmup(idle_timeout_seconds=-1)
        self.assertEqual(self.daemon.idle_timeout, 60)

    def test_invalid_socket_values_do_not_mutate_state(self):
        previous = dict(self.daemon.used)
        for value in [0, -2, True, 1.5, '60', None]:
            with self.subTest(value=value), self.assertRaises(Failure) as error:
                self.warmup(idle_timeout_seconds=value)
            self.assertEqual(error.exception.code, 2)
        with self.assertRaises(Failure):
            self.daemon.dispatch(dict(action='transcribe', protocol=1, idle_timeout_seconds=60))
        self.daemon.engines.execute.assert_not_called()
        self.assertEqual(self.daemon.used, previous)
        self.assertEqual(self.daemon.idle_timeout, 900)

    def test_cli_passes_timeout_and_rejects_invalid_before_startup(self):
        for args, expected in [([], None), (['--idle-timeout', '60'], 60), (['--idle-timeout', '-1'], -1)]:
            with self.subTest(args=args), patch('sys.argv', ['stt', 'warmup', '--json', *args]), \
                    patch.object(cli, 'ensure_server'), patch.object(cli, 'request', return_value={}) as request, \
                    contextlib.redirect_stdout(io.StringIO()):
                cli.main()
                payload = request.call_args.args[0]
                self.assertEqual(payload.get('idle_timeout_seconds'), expected)
                self.assertEqual('idle_timeout_seconds' in payload, expected is not None)
        for value in ['0', '-2', '1.5', 'abc']:
            with self.subTest(value=value), patch('sys.argv', ['stt', 'warmup', '--idle-timeout', value]), \
                    patch.object(cli, 'ensure_server') as start, contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    cli.main()
                self.assertEqual(error.exception.code, 2)
                start.assert_not_called()


if __name__ == '__main__':
    unittest.main()
