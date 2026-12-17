"""装 snd 的环境，或升级 earshot。只用标准库，用系统的 python3 跑

    python3 snd/install.py                      装环境：snd/.venv、依赖、earshot（按 earshot.lock）、~/.local/bin/snd
    python3 snd/install.py upgrade <源码目录>    换一版 earshot：装进去、跑冒烟题，过了才改 earshot.lock

earshot 从源码装（PyPI 上叫 earshot 的是另一个项目）。默认源码在 work/git-proj/earshot，
是上游的文件快照，目录里的 .upstream-sha 记着提交号；也可以是 git 仓库。PyPI 慢就加 --index 换镜像
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent          # snd/
REPO = ROOT.parent                              # ai-voice/
VENV = ROOT / '.venv'
PY = VENV / 'bin/python'
LOCK = ROOT / 'earshot.lock'
DEFAULT_SRC = Path(os.environ.get('EARSHOT_SRC') or REPO.parents[1] / 'git-proj/earshot')


def sh(*cmd, **kw):
    print('$', ' '.join(map(str, cmd)))
    subprocess.run(list(map(str, cmd)), check=True, **kw)


def lock() -> dict:
    return {k.strip(): v.strip() for k, v in (l.split('=', 1) for l in LOCK.read_text().splitlines()
                                              if '=' in l and not l.startswith('#'))}


def source_sha(src: Path) -> str | None:
    f = src / '.upstream-sha'
    if f.exists():
        return f.read_text().strip()
    try:
        return subprocess.run(['git', '-C', str(src), 'rev-parse', 'HEAD'], capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return None


def source_version(src: Path) -> str | None:
    for line in (src / 'pyproject.toml').read_text().splitlines():
        if line.startswith('version'):
            return line.split('=', 1)[1].strip().strip('"')
    return None


def install_earshot(src: Path, index: str | None) -> str:
    if not (src / 'earshot/cli.py').exists():
        sys.exit(f'{src} 不是 earshot 源码目录')
    sha = source_sha(src)
    if not sha:
        sys.exit(f'{src} 既没有 .upstream-sha 也不是 git 仓库，不知道是哪一版')
    leftovers = [p for p in (src / 'build', src / 'earshot.egg-info') if not p.exists()]
    extra = ['--index-url', index] if index else []
    sh('uv', 'pip', 'install', '--python', PY, '--no-deps', '--reinstall-package', 'earshot', src, *extra)
    for p in leftovers:   # 构建留下的目录，原来没有就删掉，不弄脏源码目录
        shutil.rmtree(p, ignore_errors=True)
    (VENV / 'earshot-sha').write_text(sha + '\n')
    return sha


def smoke() -> bool:
    """冒烟题：做一个音效、听它一次；跑在新环境里，不经过后台"""
    code = r'''
import os, sys, tempfile
sys.path.insert(0, sys.argv[1])
from snd import engine
engine.setup()
from earshot import api
d = tempfile.mkdtemp()
wav = os.path.join(d, 'x.wav')
r = api.make('door knock', out=wav)
assert os.path.getsize(wav) > 1000, 'make 没写出文件'
assert not r.get('unknown'), r.get('unknown')
m = api.match(wav, 'door knock')
print('make ok:', r['sound'], ' match:', m.get('verdict'))
assert m.get('verdict') in ('strong', 'plausible'), m
'''
    env = {**os.environ, 'SND_NO_DAEMON': '1'}
    return subprocess.run([PY, '-s', '-c', code, ROOT], env=env).returncode == 0


def link():
    bin_ = Path.home() / '.local/bin/snd'
    target = REPO / 'bin/snd'
    if bin_.is_symlink() and bin_.resolve() == target:
        return
    if bin_.exists() or bin_.is_symlink():
        print(f'! {bin_} 已存在且不是指向 {target}，没动它')
        return
    bin_.parent.mkdir(parents=True, exist_ok=True)
    bin_.symlink_to(target)
    print(f'已链接 {bin_} → {target}')


def cmd_install(a):
    lk = lock()
    src = Path(a.src).expanduser()
    sha = source_sha(src)
    if sha != lk['sha']:
        sys.exit(f"{src} 是 {(sha or '?')[:7]}，锁定的是 {lk['sha'][:7]}；换版本用 install.py upgrade {src}")
    if not PY.exists():
        sh('uv', 'venv', '--python', '3.12', VENV)
    extra = ['--index-url', a.index] if a.index else []
    sh('uv', 'pip', 'install', '--python', PY, '-r', ROOT / 'requirements.txt', *extra)
    install_earshot(src, a.index)
    link()
    print('装好了。接着：snd doctor 看缺什么（模型在全局 HF 缓存），snd skill install 给 agent 装技能')


def cmd_upgrade(a):
    if not PY.exists():
        sys.exit('还没装环境，先运行 python3 snd/install.py')
    src = Path(a.src).expanduser()
    old = lock()
    sha = install_earshot(src, a.index)
    ver = source_version(src)
    print(f"earshot {old['version']} @ {old['sha'][:7]} → {ver} @ {sha[:7]}，跑冒烟题…")
    if not smoke():
        print('冒烟题没过，earshot.lock 没改；要退回旧版：python3 snd/install.py --src <旧源码目录>')
        sys.exit(1)
    LOCK.write_text(LOCK.read_text().replace(old['sha'], sha).replace(f"version = {old['version']}", f'version = {ver}'))
    print('earshot.lock 已更新。依赖有变时对照新版 pyproject.toml 改 requirements.txt；后台会在下次调用时自动换新')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', nargs='?', default='install', choices=['install', 'upgrade'])
    ap.add_argument('src', nargs='?', default=str(DEFAULT_SRC), help='earshot 源码目录')
    ap.add_argument('--index', help='PyPI 镜像，比如 https://pypi.tuna.tsinghua.edu.cn/simple')
    a = ap.parse_args()
    (cmd_upgrade if a.action == 'upgrade' else cmd_install)(a)


if __name__ == '__main__':
    main()
