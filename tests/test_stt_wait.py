import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ai_voice.command import rest, server
from ai_voice.command.runtime import Failure


class WaitTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.daemon = server.Server(str(Path(folder.name) / 'daemon.sock'))
        self.addCleanup(self.daemon.server_close)
        self.daemon.event = Mock()
        config = patch.object(server, 'config', return_value={'build': 'test'})
        config.start()
        self.addCleanup(config.stop)
        self.gates, self.order, self.results, self.threads = {}, [], {}, []
        self.daemon.engines.execute = Mock(side_effect=self.execute)
        self.addCleanup(self.finish_all)

    def execute(self, payload, deadline):
        name = payload['text']
        self.order.append(name)
        if name in self.gates and not self.gates[name].wait(5):
            raise RuntimeError('test did not release task')
        return dict(text=name)

    def tidy(self, name, **fields):
        return self.daemon.dispatch(dict(action='tidy', protocol=1, text=name, **fields))

    def start(self, name, hold=False, **fields):
        if hold:
            self.gates[name] = threading.Event()

        def run():
            try:
                self.results[name] = self.tidy(name, **fields)
            except Exception as error:
                self.results[name] = error

        thread = threading.Thread(target=run)
        thread.start()
        self.threads.append(thread)

    def until(self, check):
        end = time.monotonic() + 2
        while not check():
            self.assertLess(time.monotonic(), end, 'condition not reached')
            time.sleep(0.005)

    def queue(self, *names, wait=5):
        for count, name in enumerate(names, self.daemon.snapshot()['waiting'] + 1):
            self.start(name, wait_seconds=wait)
            self.until(lambda: self.daemon.snapshot()['waiting'] == count)

    def finish_all(self):
        for gate in self.gates.values():
            gate.set()
        for thread in self.threads:
            thread.join(3)
            self.assertFalse(thread.is_alive())

    def busy(self):
        self.start('first', hold=True)
        self.until(lambda: self.order == ['first'])

    def test_default_and_zero_are_rejected_at_once(self):
        self.busy()
        for fields in ({}, {'wait_seconds': 0}):
            began = time.monotonic()
            with self.assertRaises(Failure) as error:
                self.tidy('now', **fields)
            self.assertEqual(error.exception.code, 3)
            self.assertLess(time.monotonic() - began, 0.2)

    def test_first_come_first_served_and_status_keeps_working(self):
        self.busy()
        self.queue('a', 'b', 'c')
        state = self.daemon.snapshot()
        self.assertEqual((state['state'], state['waiting'], state['busy']), ('tidying', 3, True))
        self.finish_all()
        self.assertEqual(self.order, ['first', 'a', 'b', 'c'])
        self.assertGreater(self.results['a']['queue_seconds'], 0)
        self.assertEqual(self.results['c']['text'], 'c')
        self.assertEqual(self.daemon.snapshot()['waiting'], 0)
        self.assertFalse(self.daemon.busy.locked())

    def test_fourth_waiter_is_rejected_at_once(self):
        self.busy()
        self.queue('a', 'b', 'c')
        began = time.monotonic()
        with self.assertRaises(Failure) as error:
            self.tidy('d', wait_seconds=5)
        self.assertEqual(error.exception.code, 3)
        self.assertIn('retry_after_seconds', error.exception.details)
        self.assertLess(time.monotonic() - began, 0.2)

    def test_timeout_looks_like_busy_and_frees_the_place(self):
        self.busy()
        self.queue('late', wait=0.2)
        self.queue('patient')
        self.until(lambda: 'late' in self.results)
        self.assertEqual(self.results['late'].code, 3)
        self.assertNotIn('task_id', self.results['late'].details)
        self.assertGreaterEqual(self.results['late'].details['queue_seconds'], 0.19)
        self.assertEqual(self.results['late'].details['task']['action'], 'tidy')
        self.assertEqual(self.daemon.snapshot()['waiting'], 1)
        self.finish_all()
        self.assertEqual(self.order, ['first', 'patient'])

    def test_waiter_gets_in_between_tasks_of_a_loop(self):
        """批量脚本做完一条马上发下一条，等着的那句要能插进去"""
        self.busy()
        self.queue('dictation')
        rejected = []

        def loop():
            self.threads[0].join()
            for index in range(20):
                try:
                    self.tidy(f'batch{index}')
                except Failure as error:
                    rejected.append(error.code)

        thread = threading.Thread(target=loop)
        thread.start()
        self.gates['first'].set()
        thread.join(3)
        self.until(lambda: 'dictation' in self.results)
        self.assertEqual(self.order[1], 'dictation')
        self.assertEqual(set(rejected) - {3}, set())

    def test_waiting_time_does_not_count_against_the_task(self):
        self.busy()
        self.gates['slow'] = threading.Event()
        self.start('slow', wait_seconds=0.3)
        self.until(lambda: self.daemon.snapshot()['waiting'] == 1)
        self.gates['first'].set()
        self.until(lambda: 'slow' in self.order)
        time.sleep(0.4)
        self.gates['slow'].set()
        self.finish_all()
        self.assertEqual(self.results['slow']['text'], 'slow')

    def test_failed_task_still_lets_the_next_one_in(self):
        self.daemon.engines.execute.side_effect = lambda payload, deadline: (
            self.execute(payload, deadline) if payload['text'] != 'first' else self.explode(payload, deadline))
        self.busy()
        self.queue('next')
        self.finish_all()
        self.assertIsInstance(self.results['first'], RuntimeError)
        self.assertEqual(self.results['next']['text'], 'next')

    def explode(self, payload, deadline):
        self.execute(payload, deadline)
        raise RuntimeError('worker died')

    def test_stop_sends_waiters_away(self):
        self.busy()
        self.queue('a', 'b')
        self.assertTrue(self.daemon.dispatch(dict(action='stop', protocol=1))['deferred'])
        self.finish_all()
        self.assertEqual(self.order, ['first'])
        self.assertEqual([self.results[name].code for name in 'ab'], [3, 3])
        self.assertIn('正在退出', str(self.results['a']))

    def test_wait_seconds_is_checked(self):
        for wait in (-1, 10.1, float('nan'), True, '2', None):
            with self.subTest(wait=wait), self.assertRaises(Failure) as error:
                self.tidy('x', wait_seconds=wait)
            self.assertEqual(error.exception.code, 2)
        with self.assertRaises(Failure) as error:
            self.daemon.dispatch(dict(action='warmup', protocol=1, model='qwen', wait_seconds=1))
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.tidy('x', wait_seconds=10)['text'], 'x')

    def test_http_passes_wait_seconds_through(self):
        self.assertEqual(rest.build('/v1/transcribe', dict(audio='/a.wav', wait_seconds=2))['wait_seconds'], 2)
        self.assertEqual(rest.build('/v1/tidy', dict(text='好', wait_seconds=0.5))['wait_seconds'], 0.5)
        self.assertNotIn('wait_seconds', rest.build('/v1/tidy', dict(text='好')))
        for path, body in (('/v1/tidy', dict(text='好', wait_seconds='2')), ('/v1/warmup', dict(wait_seconds=2))):
            with self.assertRaises(Failure) as error:
                rest.build(path, body)
            self.assertEqual(error.exception.code, 2)


if __name__ == '__main__':
    unittest.main()
