import contextlib
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ai_voice.command import cli, engine, postprocess, rest, server
from ai_voice.command.runtime import Failure


def process():
    return Mock(poll=Mock(return_value=None))


class GroupTest(unittest.TestCase):
    """识别和整理各自计时、各自释放"""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.daemon = server.Server(str(Path(self.folder.name) / 'daemon.sock'))
        self.addCleanup(self.daemon.server_close)
        self.daemon.event = Mock()
        self.daemon.engines.execute = Mock(side_effect=lambda *args: {})
        config = patch.object(server, 'config', return_value={'build': 'test'})
        config.start()
        self.addCleanup(config.stop)
        self.load()

    def load(self):
        self.workers = dict(qwen=process(), tidy=process())
        self.daemon.engines.workers = dict(self.workers)
        self.daemon.engines.ready = {'qwen', 'tidy'}

    def call(self, action, **kwargs):
        return self.daemon.dispatch(dict(action=action, model='qwen', protocol=1, **kwargs))

    def at(self, now):
        return patch.object(server.time, 'monotonic', return_value=now)

    def loaded(self):
        return self.daemon.engines.loaded()

    def test_each_group_expires_on_its_own_timer(self):
        with self.at(100):
            self.call('warmup', tidy=True, idle_timeout_seconds=-1)
            self.assertEqual(self.call('warmup', only='tidy', idle_timeout_seconds=60)['idle_timeout_seconds'], 60)
            groups = self.daemon.snapshot()['groups']
            self.assertEqual((groups['asr']['idle_timeout_seconds'], groups['tidy']['idle_timeout_seconds']), (-1, 60))
            self.assertEqual(groups['tidy']['idle_remaining_seconds'], 60)
        with self.at(159):
            self.daemon.expire_if_idle()
            self.assertEqual(self.loaded(), ['qwen', 'tidy'])
        with self.at(160):
            self.daemon.expire_if_idle()
        self.assertEqual(self.loaded(), ['qwen'])
        self.workers['tidy'].kill.assert_called_once()
        self.workers['qwen'].kill.assert_not_called()
        self.assertFalse(self.daemon.stopping.is_set())

    def test_transcribe_without_tidy_does_not_keep_tidy_alive(self):
        with self.at(0):
            self.call('warmup', tidy=True, idle_timeout_seconds=100)
        with self.at(80):
            self.call('transcribe')
        with self.at(100):
            self.daemon.expire_if_idle()
        self.assertEqual(self.loaded(), ['qwen'])
        with self.at(180):
            self.daemon.expire_if_idle()
        self.assertTrue(self.daemon.stopping.is_set())

    def test_transcribe_with_tidy_renews_both(self):
        with self.at(0):
            self.call('warmup', tidy=True, idle_timeout_seconds=100)
        with self.at(80):
            self.call('transcribe', tidy=True)
        with self.at(150):
            self.daemon.expire_if_idle()
        self.assertEqual(self.loaded(), ['qwen', 'tidy'])

    def test_whole_timeout_replaces_single_ones(self):
        self.call('warmup', only='tidy', idle_timeout_seconds=60)
        self.call('warmup', tidy=True, idle_timeout_seconds=-1)
        self.assertEqual([self.daemon.timeout_of(g) for g in ('asr', 'tidy')], [-1, -1])
        self.call('warmup')
        self.assertEqual(self.daemon.idle_timeout, -1)

    def test_release_one_all_and_nothing(self):
        result = self.call('release', only='tidy')
        self.assertEqual((result['released'], result['models'], result['deferred']), (['tidy'], ['qwen'], False))
        self.workers['tidy'].kill.assert_called_once()
        self.assertEqual(self.call('release', only='tidy')['released'], [])
        self.load()
        self.assertEqual(self.call('release')['released'], ['qwen', 'tidy'])
        self.assertFalse(self.daemon.stopping.is_set())
        self.assertFalse(self.daemon.busy.locked())

    def test_release_rejects_unknown_group(self):
        for payload in (dict(only='qwen'), dict(only='tidy', idle_timeout_seconds=5)):
            with self.assertRaises(Failure) as error:
                self.call('release', **payload)
            self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.loaded(), ['qwen', 'tidy'])

    def running(self, action, **kwargs):
        entered, release = threading.Event(), threading.Event()
        self.daemon.engines.execute = Mock(side_effect=lambda *args: (entered.set(), release.wait(5), {})[2])
        thread = threading.Thread(target=self.call, args=(action,), kwargs=kwargs)
        thread.start()
        self.assertTrue(entered.wait(1))

        def finish():
            release.set()
            thread.join(2)
        self.addCleanup(finish)
        return finish

    def test_release_while_busy_waits_for_the_task(self):
        finish = self.running('transcribe', tidy=True)
        self.assertTrue(self.call('release', only='tidy')['deferred'])
        self.daemon.expire_if_idle()
        self.assertEqual(self.loaded(), ['qwen', 'tidy'])
        self.assertTrue(self.daemon.snapshot()['groups']['tidy']['release_pending'])
        finish()
        self.daemon.expire_if_idle()
        self.assertEqual(self.loaded(), ['qwen'])
        self.assertFalse(self.daemon.snapshot()['groups']['tidy']['release_pending'])

    def test_warmup_cancels_a_pending_release(self):
        finish = self.running('warmup', tidy=True)
        self.call('release', only='tidy')
        self.assertTrue(self.call('warmup', only='tidy', idle_timeout_seconds=60)['accepted'])
        finish()
        self.daemon.expire_if_idle()
        self.assertEqual(self.loaded(), ['qwen', 'tidy'])
        self.assertEqual(self.daemon.timeout_of('tidy'), 60)
        self.assertEqual(self.daemon.timeout_of('asr'), 900)

    def test_running_warmup_does_not_absorb_models_it_will_not_load(self):
        self.running('warmup')
        for extra in (dict(tidy=True), dict(only='tidy')):
            with self.assertRaises(Failure) as error:
                self.call('warmup', **extra)
            self.assertEqual(error.exception.code, 3)
        self.assertEqual(self.call('warmup')['state'], 'warming')


class ChoiceTest(unittest.TestCase):
    """命令行和 HTTP 选模型的规则一致；老写法含义不变"""

    CASES = [([], {}, dict(tidy='auto')), (['--tidy'], dict(tidy=True), dict(tidy=True)),
             (['--only', 'asr'], dict(only='asr'), dict(only='asr')), (['--only', 'tidy'], dict(only='tidy'), dict(only='tidy')),
             (['--model', 'qwen'], dict(model='qwen'), {}), (['--model', 'qwen', '--tidy'], dict(model='qwen', tidy=True), dict(tidy=True))]

    def run_cli(self, *args, result=None):
        out = io.StringIO()
        with patch('sys.argv', ['stt', *args]), patch.object(cli, 'ensure_server'), patch.object(cli, 'probe', return_value={'pid': 1}), \
                patch.object(cli, 'request', return_value=result or {}) as request, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                cli.main()
                code = 0
            except SystemExit as error:
                code = error.code
        return code, out.getvalue(), request

    def test_same_choice_from_cli_and_http(self):
        for args, body, expected in self.CASES:
            with self.subTest(args=args):
                sent = self.run_cli('warmup', '--json', *args)[2].call_args.args[0]
                built = rest.build('/v1/warmup', body)
                for payload in (sent, built):
                    self.assertEqual({k: payload[k] for k in ('only', 'tidy') if k in payload}, expected)
                    self.assertEqual(payload['model'], 'qwen')
        self.assertNotIn('tidy', rest.build('/v1/warmup', dict(tidy=False)))

    def test_conflicts_and_unknown_values(self):
        self.assertEqual(self.run_cli('warmup', '--only', 'tidy', '--tidy')[0], 2)
        self.assertEqual(self.run_cli('release', '--only', 'qwen')[0], 2)
        for path, body in (('/v1/warmup', dict(only='asr', tidy=False)), ('/v1/warmup', dict(only='x')),
                           ('/v1/release', dict(only='x')), ('/v1/release', dict(tidy=True))):
            with self.subTest(body=body), self.assertRaises(Failure) as error:
                rest.build(path, body)
            self.assertEqual(error.exception.code, 2)

    def test_release_request(self):
        self.assertEqual(rest.build('/v1/release', {}), dict(action='release', protocol=1))
        self.assertEqual(rest.build('/v1/release', dict(only='tidy'))['only'], 'tidy')
        code, out, request = self.run_cli('release', '--only', 'tidy', result=dict(message='已释放 tidy'))
        self.assertEqual((code, out.strip(), request.call_args.args[0]), (0, '已释放 tidy', dict(action='release', only='tidy')))

    def test_messages_name_what_is_ready(self):
        done = dict(state='idle')
        self.assertIn('qwen 和整理模型 已就绪', self.run_cli('warmup', result=dict(done, tidy={}))[1])
        self.assertTrue(self.run_cli('warmup', '--only', 'tidy', result=dict(done, tidy={}))[1].startswith('整理模型 已就绪'))
        skipped = self.run_cli('warmup', result=dict(done, tidy=dict(skipped=True, reason='没装')))[1]
        self.assertTrue(skipped.startswith('qwen 已就绪') and '跳过：没装' in skipped)


class WarmupTest(unittest.TestCase):
    def execute(self, payload, problem=None):
        engines = engine.Engines()
        engines.call = Mock(side_effect=lambda name, request, deadline: dict(name=name, bounds=[]))
        wav = Mock(joinpath=Mock(return_value=Mock(read_bytes=Mock(return_value=b''))))
        audio = Mock(getnframes=Mock(return_value=1))
        with tempfile.TemporaryDirectory() as folder, patch.object(engine, 'paths', return_value=(Path(folder),) * 3), \
                patch.object(engine, 'require_model'), patch.object(engine.importlib.resources, 'files', return_value=wav), \
                patch.object(engine.wave, 'open', return_value=contextlib.nullcontext(audio)), \
                patch.object(postprocess, 'tidy_problem', return_value=problem):
            result = engines.execute(dict(action='warmup', model='qwen', **payload), 0)
        return [(c.args[0], c.args[1]['action']) for c in engines.call.call_args_list], result

    def test_loads_only_what_was_asked(self):
        asr, tidy = [('qwen', 'prepare'), ('qwen', 'warmup')], [('tidy', 'warmup')]
        for payload, expected in ((dict(tidy='auto'), asr + tidy), (dict(tidy=True), asr + tidy), ({}, asr), (dict(only='asr'), asr), (dict(only='tidy'), tidy)):
            with self.subTest(payload=payload):
                self.assertEqual(self.execute(payload)[0], expected)

    def test_missing_tidy_is_skipped_only_by_default(self):
        calls, result = self.execute(dict(tidy='auto'), '没装')
        self.assertNotIn(('tidy', 'warmup'), calls)
        self.assertEqual(result['tidy'], dict(skipped=True, reason='没装'))
        self.assertIn(('tidy', 'warmup'), self.execute(dict(tidy=True), '没装')[0])

    def test_tidy_worker_keeps_memory_wired_unless_disabled(self):
        for value, expected in ((None, '1000'), ('0', None)):
            env = {} if value is None else dict(STT_TIDY_WIRED=value)
            with self.subTest(value=value), patch.dict(engine.os.environ, env), patch.object(engine, 'launcher', return_value=['x']), \
                    patch.object(engine, 'paths', return_value=(Path('/'),) * 3), patch.object(engine.subprocess, 'Popen', side_effect=OSError) as popen:
                for name in ('tidy', 'qwen'):
                    with self.assertRaises(OSError):
                        engine.Engines().call(name, {}, 0)
                envs = [c.kwargs['env'].get('MLX_METAL_RESIDENCY_REFRESH_INTERVAL_MS') for c in popen.call_args_list]
                self.assertEqual(envs, [expected, None])


if __name__ == '__main__':
    unittest.main()
