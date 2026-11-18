import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_voice.command import diagnostics, server
from ai_voice.command.runtime import Failure


class SharedBackendTest(unittest.TestCase):
    """几份 stt（本机装的、mediacrawler 内置的）共用一个后台"""

    def check(self, state, mine='/me/stt', build='new'):
        from ai_voice.command import runtime
        with patch.object(runtime, 'install', return_value=mine), \
                patch.object(runtime, 'config', return_value=dict(build=build)):
            return runtime.shared(dict(dict(build='new', install='/me/stt', protocol=runtime.PROTOCOL), **state))

    def test_same_build_or_other_compatible_install_is_shared(self):
        self.assertIsNone(self.check({}))
        self.assertIsNone(self.check(dict(build='other', install='/Applications/MediaCrawler Studio.app/stt')))

    def test_own_old_build_must_be_stopped(self):
        with self.assertRaisesRegex(Failure, '重新构建前'):
            self.check(dict(build='old'))

    def test_other_install_with_different_protocol_or_unknown_owner_is_refused(self):
        with self.assertRaisesRegex(Failure, '/other/stt'):
            self.check(dict(build='other', install='/other/stt', protocol=99))
        with self.assertRaisesRegex(Failure, '旧版 stt'):
            self.check(dict(build='other', install=None))

    def test_status_says_whether_the_backend_is_usable(self):
        from ai_voice.command import runtime
        state = dict(build='other', install='/other/stt', protocol=runtime.PROTOCOL)
        with patch.object(diagnostics, 'probe', return_value=dict(state)), \
                patch.object(diagnostics, 'config', return_value=dict(build='new')), \
                patch.object(diagnostics, 'install', return_value='/me/stt'), \
                patch.object(runtime, 'install', return_value='/me/stt'), \
                patch.object(runtime, 'config', return_value=dict(build='new')):
            value = diagnostics.status()
        self.assertEqual((value['usable'], value['same_install'], value['build_matches']), (True, False, False))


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

    def test_busy_failure_estimates_from_audio_length_and_last_speed(self):
        request = dict(action='transcribe', model='qwen', protocol=1)
        measured, entered, release = threading.Event(), threading.Event(), threading.Event()
        with tempfile.TemporaryDirectory() as folder, patch.object(server, 'config', return_value={'build': 'test'}):
            with server.Server(str(Path(folder) / 'daemon.sock')) as daemon:
                def execute(*args):
                    entered.set()
                    measured.wait(2)
                    daemon.engines.measure(3000)
                    release.wait(2)
                    return {'text': 'hello'}
                daemon.engines.execute = execute
                thread = threading.Thread(target=daemon.dispatch, args=(request,))
                thread.start()
                self.assertTrue(entered.wait(1))
                def busy():
                    with self.assertRaises(Failure) as caught:
                        daemon.dispatch(request)
                    self.assertEqual(caught.exception.code, 3)
                    return caught.exception.details
                try:
                    # 切段完之前不知道音频多长
                    details = busy()
                    self.assertIsNone(details['retry_after_seconds'])
                    self.assertEqual(details['task']['action'], 'transcribe')
                    measured.set()
                    for _ in range(100):
                        if daemon.snapshot()['task'].get('audio_seconds'):
                            break
                        threading.Event().wait(0.01)
                    details = busy()
                    self.assertEqual(details['task']['audio_seconds'], 3000)
                    self.assertIn(details['retry_after_seconds'], (99, 100))
                    self.assertIn(daemon.snapshot()['task']['estimated_remaining_seconds'], (99, 100))
                finally:
                    release.set()
                    thread.join()
                # 太快的任务不把倍速带偏，封顶 100 倍
                self.assertEqual(daemon.speed, 100)


if __name__ == '__main__':
    unittest.main()
