"""在当前进程里准备并执行 earshot：后台和兜底的本地执行共用

准备：模型固定从全局 HF 缓存读、默认不联网下载；读解码缓存时顺手更新文件时间，给清理判断「多久没用」
（APFS 读文件不更新访问时间，只能自己记）。这些都在 snd 这层做，不改 earshot 源码
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import sys
import tempfile
import time

from . import paths

_ready = False
_make_warm = False   # 做过一次音效：numba 编译好了，音效数据进了内存

# 帮助、报错和提示里的命令换成 snd（「earshot make」「earshot doctor --fetch」「earshot describe: error」），
# 免得 agent 照着去跑没装的 earshot；只认「earshot 命令名」和「earshot:」，不碰路径和普通句子
_NAME = None


def rename(text: str) -> str:
    global _NAME
    if _NAME is None:
        from earshot.cli import COMMANDS
        cmds = '|'.join(sorted(COMMANDS, key=len, reverse=True))
        _NAME = re.compile(rf'(?<![\w/.~-])earshot(?=: | (?:{cmds})\b)')
    return _NAME.sub('snd', text)


def setup() -> None:
    global _ready
    if _ready:
        return
    # 默认不联网：缺模型就报错，让人用 snd doctor --fetch 显式下载
    os.environ.setdefault('EARSHOT_OFFLINE', '1')
    import earshot.config as config
    config.HF_CACHE = paths.hf_cache()
    _touch_decoded()
    _ready = True


def _touch_decoded() -> None:
    """包一层 audio.load：命中解码缓存后更新那个 .npy 的修改时间（缓存的键只看源文件，不看 .npy 自己的时间）"""
    from earshot import audio, config
    if getattr(audio.load, '_snd', False):
        return
    orig = audio.load

    def load(path, sr=audio.SR, mono=False, start=None, end=None, cache=True):
        x = orig(path, sr=sr, mono=mono, start=start, end=end, cache=cache)
        if cache:
            with contextlib.suppress(Exception):
                npy = os.path.join(config.DEC_CACHE, audio._key(path, sr, 1 if mono else 2) + '.npy')
                os.utime(npy)
        return x

    load._snd = True
    audio.load = load


class Stream(io.TextIOBase):
    """把 print 的文本交给 sink（后台：发回客户端；本地：写真终端），需要时顺手改命令名"""

    def __init__(self, sink):
        self.sink = sink

    def writable(self):
        return True

    def isatty(self):
        return False

    def write(self, s):
        if s:
            self.sink(rename(s))
        return len(s)

    def reconfigure(self, **kw):   # earshot 会调 sys.stdout.reconfigure(errors=...)
        pass


def run(argv: list[str], cwd: str, out, err) -> int:
    """在 cwd 下执行 earshot 的一条命令，输出交给 out / err，返回退出码"""
    global _make_warm
    setup()
    from earshot import cli
    old = os.getcwd(), sys.stdout, sys.stderr
    os.chdir(cwd)
    sys.stdout, sys.stderr = Stream(out), Stream(err)
    try:
        code = cli.main(argv)
    except SystemExit as e:   # argparse 参数错误、-h 都走 sys.exit
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if not isinstance(e.code, (int, type(None))):
            err(f'{e.code}\n')
    except KeyboardInterrupt:
        code = 130
    except BaseException as e:   # earshot 自己会把异常转成一行错误，这里只兜底
        err(f'snd: {type(e).__name__}: {e}\n')
        code = 1
    finally:
        with contextlib.suppress(Exception):
            sys.stdout.flush()
        sys.stdout, sys.stderr = old[1], old[2]
        os.chdir(old[0])
    if argv[:1] == ['make'] and code == 0:
        _make_warm = True
    return code


def warmup(only: str | None, say) -> dict:
    """only: None 全部，make 只做音效，listen 只听声音；返回各部分耗时"""
    global _make_warm
    setup()
    from earshot import api
    took = {}
    with tempfile.TemporaryDirectory(prefix='snd-warm-') as d:
        wav = os.path.join(d, 'click.wav')
        t = time.time()
        say('做音效：编译合成代码…\n')
        with contextlib.redirect_stdout(io.StringIO()):
            api.make('soft click', out=wav)
        _make_warm = True
        took['make'] = round(time.time() - t, 2)
        if only != 'make':
            t = time.time()
            say('听声音：加载 CLAP 和 AST…\n')
            with contextlib.redirect_stdout(io.StringIO()):
                api.describe(wav)
            took['listen'] = round(time.time() - t, 2)
    return took


def loaded() -> dict:
    """已经热起来的部分；只看内存里的单例，不触发加载"""
    out = {'make': _make_warm, 'clap': False, 'ast': False}
    for name in ('clap', 'ast'):
        m = sys.modules.get(f'earshot.models.{name}')
        out[name] = bool(m and getattr(m, '_inst', None) is not None)
    return out
