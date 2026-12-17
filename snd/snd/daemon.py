"""常驻后台：持有 earshot 和模型，经 Unix Socket 接 CLI 的请求

- 一次只执行一个任务（要切目录、接管 stdout，都是进程级状态）；别的请求排队，最多等客户端给的秒数
- 前面是长任务（build、forge 这类）或客户端要求不等时，立刻回繁忙
- 空闲超过 idle_timeout 秒整个进程退出，内存全部还掉；-1 不退
- 客户端的构建号和自己不一样：回 draining，等手上的任务做完就退出，客户端再拉起新的
"""
from __future__ import annotations

import json
import logging
import os
import resource
import socket
import subprocess
import sys
import threading
import time

from . import clean, engine, paths, proto

IDLE_DEFAULT = 600
# 可能跑几十秒到几分钟的命令：在跑这些时，新请求不排队，直接告诉对方在忙什么
LONG = {'build', 'forge', 'fit', 'kit', 'timeline', 'critique', 'profile', 'sheet', 'gallery', 'llm'}
LONG_AFTER = 30   # 其他命令跑超过这么久也按长任务算

log = logging.getLogger('snd')


class Daemon:
    def __init__(self):
        self.build = paths.build_id()
        self.started = time.time()
        self.idle_timeout = int(os.environ.get('SND_IDLE_TIMEOUT') or IDLE_DEFAULT)
        self.last_done = time.time()
        self.work = threading.Lock()       # 同一时间只跑一个任务
        self.state = threading.Lock()      # 保护下面这些字段
        self.task = None                   # {'id', 'cmd', 'argv', 'started'}
        self.last_task = None
        self.waiting = 0
        self.draining = None               # None / 'stale' / 'stop'
        self.seq = 0
        self.sock = None

    # ---------- 生命周期 ----------

    def serve(self):
        paths.RUN.mkdir(parents=True, exist_ok=True)
        os.chmod(paths.RUN, 0o700)
        if paths.SOCK.exists():
            paths.SOCK.unlink()
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(str(paths.SOCK))
        self.sock.listen(16)
        paths.PID.write_text(str(os.getpid()))
        engine.setup()
        log.info(json.dumps({'event': 'daemon_started', 'pid': os.getpid(), 'build': self.build,
                             'idle_timeout': self.idle_timeout}))
        threading.Thread(target=self._timer, daemon=True).start()
        threading.Thread(target=self._clean, daemon=True).start()
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def exit(self, why):
        log.info(json.dumps({'event': 'daemon_stopped', 'why': why}))
        for p in (paths.SOCK, paths.PID):
            try:
                p.unlink()
            except FileNotFoundError:
                pass
        logging.shutdown()
        os._exit(0)   # torch 的线程池有时会拖住正常退出

    def _timer(self):
        while True:
            time.sleep(1)
            with self.state:
                busy = self.task is not None or self.waiting > 0
                idle = time.time() - self.last_done
                draining = self.draining
            if busy:
                continue
            if draining:
                self.exit(draining)
            if self.idle_timeout > 0 and idle > self.idle_timeout:
                self.exit('idle')
            if clean.due():
                threading.Thread(target=self._clean, daemon=True).start()

    def _clean(self):
        try:
            r = clean.auto()
            if r:
                log.info(json.dumps({'event': 'cleaned', **r}))
        except Exception as e:
            log.warning(f'clean failed: {e}')

    # ---------- 请求 ----------

    def _handle(self, conn):
        with conn:
            try:
                req = next(proto.lines(conn))
                op = req.get('op')
                if op == 'status':
                    proto.send(conn, {'t': 'status', **self.status(req.get('build'))})
                elif op == 'stop':
                    proto.send(conn, {'t': 'stop', **self.stop()})
                elif op in ('run', 'warmup'):
                    self._task(conn, req)
                else:
                    proto.send(conn, {'t': 'err', 'd': f'snd: 后台不认识的请求 {op}\n'})
                    proto.send(conn, {'t': 'exit', 'code': 2})
            except (BrokenPipeError, ConnectionResetError, StopIteration):
                pass
            except Exception as e:
                log.exception(f'request failed: {e}')

    def _busy(self, why):
        t = self.task
        return {'t': 'busy', 'why': why,
                'task': t and {'cmd': t['cmd'], 'elapsed_seconds': round(time.time() - t['started'], 1)},
                'waiting': self.waiting}

    def _task(self, conn, req):
        if req.get('build') and req['build'] != self.build and not self.draining:
            with self.state:
                self.draining = 'stale'
            log.info(json.dumps({'event': 'stale', 'client_build': req['build']}))
        with self.state:
            if self.draining:
                return proto.send(conn, {'t': 'draining', 'why': self.draining})
            t = self.task
            if t and (req.get('wait', 0) <= 0 or t['cmd'] in LONG or time.time() - t['started'] > LONG_AFTER):
                return proto.send(conn, self._busy('long' if t['cmd'] in LONG else 'no_wait'))
            self.waiting += 1
        got = self.work.acquire(timeout=max(0.0, float(req.get('wait', 0))))
        with self.state:
            self.waiting -= 1
            if not got:
                return proto.send(conn, self._busy('timeout'))
            if self.draining:   # 排队期间后台决定退出了
                self.work.release()
                return proto.send(conn, {'t': 'draining', 'why': self.draining})
            self.seq += 1
            cmd = req['argv'][0] if req['op'] == 'run' and req['argv'] else req['op']
            self.task = {'id': self.seq, 'cmd': cmd, 'started': time.time()}
        log.info(json.dumps({'event': 'task_started', 'id': self.seq, 'argv': req.get('argv') or ['warmup']}))
        dead = False

        def sink(kind):
            def f(text):
                nonlocal dead
                if dead:
                    return
                try:
                    proto.send(conn, {'t': kind, 'd': text})
                except OSError:   # 客户端被 Ctrl+C 了，任务照常做完，输出丢掉
                    dead = True
            return f

        code, extra = 1, {}
        try:
            if req['op'] == 'run':
                code = engine.run(req['argv'], req['cwd'], sink('out'), sink('err'))
            else:
                extra['took'] = engine.warmup(req.get('only'), sink('err'))
                if req.get('idle_timeout') is not None:
                    self.idle_timeout = int(req['idle_timeout'])
                extra['idle_timeout'] = self.idle_timeout
                code = 0
        except Exception as e:
            sink('err')(f'snd: {type(e).__name__}: {e}\n')
            log.exception('task failed')
        finally:
            with self.state:
                t = self.task
                self.last_task = {'id': t['id'], 'cmd': t['cmd'], 'exit_code': code,
                                  'seconds': round(time.time() - t['started'], 2)}
                self.task = None
                self.last_done = time.time()
            self.work.release()
            log.info(json.dumps({'event': 'task_done', **self.last_task}))
        if not dead:
            try:
                proto.send(conn, {'t': 'exit', 'code': code, **extra})
            except OSError:
                pass

    def stop(self):
        with self.state:
            busy = self.task is not None or self.waiting > 0
            self.draining = 'stop'
        # 不忙时计时线程一秒内退出；忙时等手上和排队的任务做完
        return {'accepted': True, 'deferred': busy}

    def status(self, client_build=None):
        with self.state:
            t, idle = self.task, time.time() - self.last_done
            busy = t is not None or self.waiting > 0
            out = {
                'running': True, 'pid': os.getpid(), 'version': paths.VERSION,
                'earshot': paths.earshot_version(), 'earshot_sha': paths.installed_sha(),
                'build': self.build, 'build_matches': None if client_build is None else client_build == self.build,
                'uptime_seconds': round(time.time() - self.started),
                'state': self.draining and 'stopping' or ('busy' if busy else 'idle'),
                'idle_timeout_seconds': self.idle_timeout,
                'idle_remaining_seconds': None if busy or self.idle_timeout < 0
                else max(0, round(self.idle_timeout - idle)),
                'task': t and {'id': t['id'], 'cmd': t['cmd'], 'elapsed_seconds': round(time.time() - t['started'], 1)},
                'waiting': self.waiting, 'last_task': self.last_task, 'loaded': engine.loaded(),
            }
        out['rss_mb'] = _rss_mb()
        out['peak_rss_mb'] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 ** 2)   # macOS 是字节
        out['socket'], out['log'] = str(paths.SOCK), str(paths.LOG)
        return out


def _rss_mb():
    try:
        kb = subprocess.run(['ps', '-o', 'rss=', '-p', str(os.getpid())], capture_output=True, text=True,
                            timeout=3).stdout.strip()
        return round(int(kb) / 1024)
    except Exception:
        return None


def main():
    # 客户端拉起后台时已经把 stdout / stderr 接到日志文件；任务期间 sys.stderr 会被换掉，所以绑原始的那个
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s',
                        handlers=[logging.StreamHandler(sys.__stderr__)])
    try:
        Daemon().serve()
    except Exception:
        log.exception('daemon crashed')
        sys.exit(1)
