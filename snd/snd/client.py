"""snd 命令入口：自己的管理命令在这里处理，其余命令原样交给常驻后台里的 earshot

只用标准库，不导入 numpy 和 earshot，每次调用只多几十毫秒
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import socket
import subprocess
import sys
import time

from . import paths, proto

OWN = ('warmup', 'status', 'stop', 'logs', 'doctor', 'clean', 'skill')
WAIT = 120             # 前面有任务时最多排队多少秒
START_TIMEOUT = 20     # 等后台就绪最多多少秒
EXIT_BUSY = 3

HELP = """snd：earshot 的常驻包装，做音效、听声音，模型只加载一次

  snd <earshot 命令> ...     原样交给 earshot，参数一样：make、describe、match、rank、find、build …
  snd warmup [--only make|listen] [--idle-timeout 秒|-1]
                            提前预热；默认全部（约 2 GB），空闲 10 分钟后自动退出
  snd status                后台状态（不会拉起后台）
  snd stop                  停后台，释放内存
  snd logs [--tail N]       后台日志
  snd doctor [--fetch]      检查环境、模型、ffmpeg、技能，缺什么给补救命令
  snd clean [--all|--dry-run]
                            清 earshot 的解码缓存（平时自动清）
  snd skill [show [主题]|install]
                            给 agent 的用法

通用：--no-wait 前面有任务时不排队，直接返回繁忙（退出码 3）
      SND_NO_DAEMON=1 不用后台，在当前进程里跑
"""

_CJK = re.compile(r'[㐀-鿿豈-﫿]')
TEXT_CMDS = {'make', 'build', 'match', 'rank', 'find'}
PATH_OPTS = {'-o', '--output', '--out', '--spec', '--recipe', '--sprite', '--check'}


def chinese_request(argv: list[str]) -> str | None:
    """earshot 只认英文描述，中文会被随便配一个还不报错：在这里拦下，返回那段中文"""
    if not argv or argv[0] not in TEXT_CMDS:
        return None
    prev = None
    for a in argv[1:]:
        if a.startswith('--') and '=' in a:
            key, val = a.split('=', 1)
            if key not in PATH_OPTS and _CJK.search(val):
                return val
        elif _CJK.search(a) and prev not in PATH_OPTS and not os.path.exists(a):
            return a
        prev = a
    return None


# ---------- 连接后台 ----------

def _connect(timeout=None):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    if timeout:
        s.settimeout(timeout)
    s.connect(str(paths.SOCK))
    s.settimeout(None)
    return s


def _alive() -> bool:
    try:
        _connect(2).close()
        return True
    except OSError:
        return False


def _start() -> None:
    """拉起后台；用文件锁防止几个调用同时去拉"""
    paths.RUN.mkdir(parents=True, exist_ok=True)
    os.chmod(paths.RUN, 0o700)
    with open(paths.START_LOCK, 'w') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        if _alive():
            return
        log = open(paths.LOG, 'w')
        subprocess.Popen([sys.executable, '-s', str(paths.ROOT / 'run.py'), '__daemon__'],
                         stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True,
                         cwd=str(paths.ROOT))
        end = time.time() + START_TIMEOUT
        while time.time() < end:
            if _alive():
                return
            time.sleep(0.1)
        raise OSError(f'后台 {START_TIMEOUT} 秒内没就绪，看 {paths.LOG}')


def _wait_gone(limit=WAIT + 30) -> bool:
    end = time.time() + limit
    while time.time() < end:
        if not _alive():
            return True
        time.sleep(0.3)
    return False


def _request(msg: dict, start=True):
    """发请求并逐条返回消息；后台在换版本或在停时，等它退出再拉起新的重发一次"""
    for attempt in range(2):
        if start and not _alive():
            _start()
        s = _connect()
        proto.send(s, msg)
        retry = False
        for m in proto.lines(s):
            if m['t'] == 'draining' and attempt == 0:
                if m['why'] == 'stale':
                    sys.stderr.write('snd: 代码更新了，等旧后台做完手上的任务后换新的…\n')
                if not _wait_gone():
                    raise OSError('旧后台一直没退出')
                retry = True
                break
            yield m
        s.close()
        if not retry:
            return


# ---------- 透传 earshot 命令 ----------

_REAL = {'out': sys.stdout, 'err': sys.stderr}   # 本地执行时 sys.stdout 会被换掉，这里留住真终端


def _out(kind, text):
    stream = _REAL[kind]
    stream.write(text)
    stream.flush()


def run_local(argv) -> int:
    from . import engine
    return engine.run(argv, os.getcwd(), lambda t: _out('out', t), lambda t: _out('err', t))


def run_remote(argv, wait) -> int:
    msg = {'op': 'run', 'argv': argv, 'cwd': os.getcwd(), 'build': paths.build_id(), 'wait': wait}
    for m in _request(msg):
        t = m['t']
        if t in ('out', 'err'):
            _out(t, m['d'])
        elif t == 'exit':
            return m['code']
        elif t == 'busy':
            task = m.get('task') or {}
            why = {'long': '前面在跑长任务', 'no_wait': '前面有任务', 'timeout': f'排队超过 {wait} 秒'}[m['why']]
            sys.stderr.write(f"snd: 繁忙，{why}（{task.get('cmd')} 已跑 {task.get('elapsed_seconds')} 秒，"
                             f"另有 {m.get('waiting', 0)} 个在排队），稍后再试\n")
            return EXIT_BUSY
        elif t == 'draining':
            sys.stderr.write('snd: 后台正在退出，稍后再试\n')
            return EXIT_BUSY
    sys.stderr.write('snd: 后台中途断开，看 snd logs\n')
    return 1


def passthrough(argv) -> int:
    wait = WAIT
    if '--no-wait' in argv:
        argv = [a for a in argv if a != '--no-wait']
        wait = 0
    if argv[:1] == ['mcp']:
        sys.stderr.write('snd: 不提供 mcp，直接用 snd 命令\n')
        return 2
    zh = chinese_request(argv)
    if zh:
        sys.stderr.write(f'snd {argv[0]}: 描述要用英文（earshot 只认英文，中文会被随便配一个且不报错）：{zh}\n')
        return 2
    # 读 stdin 的（recipe --check -）和明确不要后台的，在当前进程跑
    if os.environ.get('SND_NO_DAEMON') or '-' in argv:
        return run_local(argv)
    try:
        return run_remote(argv, wait)
    except KeyboardInterrupt:
        return 130
    except OSError as e:
        sys.stderr.write(f'snd: 后台用不了（{e}），改在当前进程里跑\n')
        return run_local(argv)


# ---------- 管理命令 ----------

def cmd_warmup(a) -> int:
    msg = {'op': 'warmup', 'only': a.only, 'idle_timeout': a.idle_timeout, 'build': paths.build_id(), 'wait': WAIT}
    for m in _request(msg):
        if m['t'] in ('out', 'err'):
            _out('err', m['d'])
        elif m['t'] == 'exit':
            if a.json:
                print(json.dumps({k: v for k, v in m.items() if k != 't'}, ensure_ascii=False))
            elif m['code'] == 0:
                took = '，'.join(f'{k} {v} 秒' for k, v in m.get('took', {}).items())
                idle = m.get('idle_timeout')
                keep = '一直保留' if idle == -1 else f'空闲 {idle} 秒后退出'
                print(f'就绪（{took}），{keep}')
            return m['code']
        elif m['t'] == 'busy':
            sys.stderr.write('snd: 繁忙，稍后再试\n')
            return EXIT_BUSY
    return 1


def status() -> dict:
    if not _alive():
        return {'running': False, 'state': 'not_running', 'socket': str(paths.SOCK), 'log': str(paths.LOG)}
    for m in _request({'op': 'status', 'build': paths.build_id()}, start=False):
        return {k: v for k, v in m.items() if k != 't'}
    return {'running': None, 'state': 'unreachable'}


def cmd_status(a) -> int:
    s = status()
    if a.json or not s.get('running'):
        print(json.dumps(s, ensure_ascii=False, indent=None if a.json else 1))
        return 0 if s.get('running') is not None else 1
    ld = s['loaded']
    parts = [n for n, k in (('做音效', 'make'), ('CLAP', 'clap'), ('AST', 'ast')) if ld.get(k)] or ['还没加载']
    idle = s['idle_remaining_seconds']
    task = s['task']
    print(f"{s['state']}  pid {s['pid']}  内存 {s['rss_mb']} MB（峰值 {s['peak_rss_mb']}）  已加载 {'、'.join(parts)}")
    if task:
        print(f"在跑 {task['cmd']}（{task['elapsed_seconds']} 秒），排队 {s['waiting']}")
    elif idle is not None:
        print(f'{idle} 秒后空闲退出')
    else:
        print('不会自动退出')
    print(f"snd {s['version']}  earshot {s['earshot']} @ {(s['earshot_sha'] or '?')[:7]}  构建 {s['build']}"
          + ('' if s['build_matches'] is not False else '（代码已更新，下次调用会换新后台）'))
    return 0


def cmd_stop(a) -> int:
    if not _alive():
        print('后台没在运行')
        return 0
    r = next(_request({'op': 'stop'}, start=False))
    if r.get('deferred'):
        print('手上的任务做完后退出')
        return 0
    print('已停止' if _wait_gone(5) else '已请求停止，还没退出')
    return 0


def cmd_logs(a) -> int:
    if a.path:
        print(paths.LOG)
        return 0
    if not paths.LOG.exists():
        print('还没有日志')
        return 0
    lines = paths.LOG.read_text(errors='replace').splitlines()
    print('\n'.join(lines[-a.tail:]))
    return 0


def cmd_clean(a) -> int:
    from . import clean
    r = clean.clean(dry=a.dry_run, everything=a.all)
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        verb = '会删' if r['dry_run'] else '删了'
        print(f"解码缓存 {r['files']} 个文件 {r['total_mb']} MB，{verb} {r['removed']} 个，{r['freed_mb']} MB（{r['dir']}）")
    return 0


def own(argv) -> int:
    ap = argparse.ArgumentParser(prog='snd', add_help=False)
    sub = ap.add_subparsers(dest='cmd')
    w = sub.add_parser('warmup')
    w.add_argument('--only', choices=['make', 'listen'])
    w.add_argument('--idle-timeout', type=int)
    w.add_argument('--json', action='store_true')
    s = sub.add_parser('status')
    s.add_argument('--json', action='store_true')
    sub.add_parser('stop')
    lg = sub.add_parser('logs')
    lg.add_argument('--tail', type=int, default=50)
    lg.add_argument('--path', action='store_true')
    d = sub.add_parser('doctor')
    d.add_argument('--fetch', action='store_true')
    d.add_argument('--json', action='store_true')
    c = sub.add_parser('clean')
    c.add_argument('--all', action='store_true')
    c.add_argument('--dry-run', action='store_true')
    c.add_argument('--json', action='store_true')
    k = sub.add_parser('skill')
    k.add_argument('action', nargs='?', default='show', choices=['show', 'install', 'uninstall'])
    k.add_argument('topic', nargs='?')
    a = ap.parse_args(argv)
    if a.cmd == 'warmup':
        if a.idle_timeout is not None and a.idle_timeout != -1 and a.idle_timeout <= 0:
            ap.error('--idle-timeout 要正整数秒，或 -1 表示不自动退出')
        return cmd_warmup(a)
    if a.cmd == 'doctor':
        from . import doctor
        return doctor.main(a.fetch, a.json)
    if a.cmd == 'skill':
        from . import skill
        return skill.main(a.action, a.topic)
    return {'status': cmd_status, 'stop': cmd_stop, 'logs': cmd_logs, 'clean': cmd_clean}[a.cmd](a)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ['__daemon__']:
        from . import daemon
        daemon.main()
        return 0
    if not argv or argv[0] in ('-h', '--help', 'help'):
        sys.stdout.write(HELP)
        return 0
    if argv[0] == '--version':
        print(f'snd {paths.VERSION}（earshot {paths.earshot_version()} @ {(paths.installed_sha() or "?")[:7]}）')
        return 0
    if argv[0] in OWN:
        return own(argv)
    return passthrough(argv)
