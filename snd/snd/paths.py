"""路径、版本和构建号。只用标准库：客户端每次调用都会导入，不能拖慢启动"""
from __future__ import annotations

import hashlib
import os
from importlib import metadata
from pathlib import Path

VERSION = '0.1.0'
PKG = Path(__file__).resolve().parent            # snd/snd
ROOT = PKG.parent                                # snd/
LOCK = ROOT / 'earshot.lock'
VENV = ROOT / '.venv'
SKILL = ROOT / 'skill'

# 后台的 Socket、进程号、日志：SND_HOME 优先，否则和 stt 一样放在 ~/Library/Caches 下（私有、不会被系统清理）
HOME = Path(os.environ.get('SND_HOME') or Path.home() / 'Library/Caches/snd')
RUN = HOME / 'run'
SOCK = RUN / 'daemon.sock'
PID = RUN / 'daemon.pid'
LOG = RUN / 'daemon.log'
START_LOCK = RUN / 'start.lock'
CLEAN_STAMP = RUN / 'clean.stamp'

# earshot 自己的缓存（向量、解码），默认 ~/.cache/earshot，跟着 EARSHOT_HOME 走
EARSHOT_HOME = Path(os.environ.get('EARSHOT_HOME') or Path.home() / '.cache/earshot')
DECODED = EARSHOT_HOME / 'decoded'


def hf_cache() -> str:
    """全局 Hugging Face 缓存，规则同 huggingface_hub：HF_HUB_CACHE > HF_HOME/hub > ~/.cache/huggingface/hub"""
    return os.environ.get('HF_HUB_CACHE') or os.path.join(
        os.environ.get('HF_HOME') or os.path.expanduser('~/.cache/huggingface'), 'hub')


def lock() -> dict:
    """earshot.lock：固定的上游提交号和版本"""
    out = {}
    for line in LOCK.read_text().splitlines():
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            out[k.strip()] = v.strip()
    return out


def earshot_version() -> str | None:
    try:
        return metadata.version('earshot')
    except metadata.PackageNotFoundError:
        return None


def installed_sha() -> str | None:
    """setup.sh 装 earshot 时记下的提交号"""
    p = VENV / 'earshot-sha'
    return p.read_text().strip() if p.exists() else None


def build_id() -> str:
    """snd 源码的修改时间 + 装好的 earshot 提交号和版本；客户端和后台各算一次，对不上就让后台空闲时重启"""
    h = hashlib.sha256()
    for f in sorted(PKG.glob('*.py')):
        h.update(f'{f.name}:{f.stat().st_mtime_ns}'.encode())
    h.update(f'{installed_sha()}:{earshot_version()}'.encode())
    return h.hexdigest()[:10]
