import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_voice.command import engine, runtime, server


class CommandTest(unittest.TestCase):
    def test_process_lock_releases_after_exception(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'lock'
            with self.assertRaisesRegex(ValueError, 'failure'):
                with runtime.file_lock(path):
                    with self.assertRaises(runtime.Failure):
                        with runtime.file_lock(path):
                            self.fail('second owner')
                    raise ValueError('failure')
            with runtime.file_lock(path):
                self.assertTrue(path.exists())

    def test_socket_protocol_handles_fragmented_response(self):
        left, right = socket.socketpair()
        try:
            def send():
                right.sendall(b'{"ok":')
                time.sleep(.02)
                right.sendall(b'true}\n')
            thread = threading.Thread(target=send)
            thread.start()
            self.assertEqual(runtime.receive(left), {'ok': True})
            thread.join()
        finally:
            left.close()
            right.close()

    def test_busy_returns_immediately_and_recovers_from_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            entered, release = threading.Event(), threading.Event()
            with server.Server(str(Path(folder) / 'daemon.sock')) as daemon:
                def execute(*args):
                    entered.set()
                    release.wait(2)
                    raise runtime.Failure('model failed')
                daemon.engines.execute = execute
                errors = []
                def invoke():
                    try:
                        daemon.dispatch(dict(action='warmup', protocol=1))
                    except runtime.Failure as error:
                        errors.append(str(error))
                thread = threading.Thread(target=invoke)
                thread.start()
                self.assertTrue(entered.wait(1))
                started = time.monotonic()
                with self.assertRaises(runtime.Failure) as caught:
                    daemon.dispatch(dict(action='warmup', protocol=1))
                self.assertEqual(caught.exception.code, 3)
                self.assertLess(time.monotonic() - started, .1)
                with self.assertRaises(runtime.Failure):
                    daemon.dispatch(dict(action='stop', protocol=1))
                release.set()
                thread.join()
                self.assertEqual(errors, ['model failed'])
                self.assertFalse(daemon.busy.locked())
                self.assertEqual(daemon.dispatch(dict(action='stop', protocol=1)), {'stopped': True})

    def test_timeout_kills_worker_before_releasing_it(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as folder:
            proc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            pool = engine.Engines()
            pool.workers['qwen'] = proc
            with self.assertRaises(runtime.Failure) as caught:
                pool.call('qwen', {'action': 'warmup'}, time.monotonic() + .1)
            self.assertEqual(caught.exception.code, 4)
            self.assertIsNotNone(proc.poll())
            self.assertNotIn('qwen', pool.workers)

    def test_local_sherpa_never_falls_back_to_download(self):
        from ai_voice.stt.engines import sherpa_onnx
        from huggingface_hub.errors import LocalEntryNotFoundError
        with patch('huggingface_hub.snapshot_download', side_effect=LocalEntryNotFoundError('missing')) as download:
            with self.assertRaises(FileNotFoundError):
                sherpa_onnx.load_model(local_only=True)
            self.assertEqual(download.call_count, 1)
            self.assertTrue(download.call_args.kwargs['local_files_only'])

    def test_local_nano_never_falls_back_to_download(self):
        from ai_voice.stt.engines import funasr_models
        with patch('modelscope.snapshot_download', side_effect=FileNotFoundError('missing')) as download:
            with self.assertRaises(FileNotFoundError):
                funasr_models.load_model('fun-asr-nano-2512', local_only=True)
            self.assertEqual(download.call_count, 1)
            self.assertTrue(download.call_args.kwargs['local_files_only'])


if __name__ == '__main__':
    unittest.main()
