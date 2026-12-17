"""清理 earshot 的解码缓存：听过的每个文件都会解码成 48 kHz float32 存一份，earshot 自己从不删

规则：超过 DAYS 天没用过的删掉；剩下的总量超过 MAX_GB，从最久没用的开始删到上限以下
「用过」看 .npy 的修改时间：snd 每次命中缓存都会更新它（engine._touch_decoded）
只删解码缓存；向量缓存很小，留着让重复查询更快
"""
from __future__ import annotations

import os
import time

from . import paths

DAYS = 7
MAX_GB = 2.0
EVERY = 86400   # 后台常驻时多久清一次


def scan() -> list[tuple[float, int, str]]:
    out = []
    if not paths.DECODED.is_dir():
        return out
    with os.scandir(paths.DECODED) as it:
        for e in it:
            if e.is_file() and e.name.endswith('.npy'):
                st = e.stat()
                out.append((st.st_mtime, st.st_size, e.path))
    return out


def plan(files, days=DAYS, max_gb=MAX_GB, now=None, everything=False):
    """返回要删的文件；纯函数，方便测"""
    if everything:
        return [f for _, _, f in files]
    now = now or time.time()
    cut = now - days * 86400
    old = [f for t, _, f in files if t < cut]
    keep = sorted((x for x in files if x[0] >= cut), key=lambda x: x[0])   # 旧的在前
    total = sum(s for _, s, _ in keep)
    limit = max_gb * 1024 ** 3
    extra = []
    for t, s, f in keep:
        if total <= limit:
            break
        extra.append(f)
        total -= s
    return old + extra


def clean(days=DAYS, max_gb=MAX_GB, dry=False, everything=False) -> dict:
    files = scan()
    size = {f: s for _, s, f in files}
    todo = plan(files, days, max_gb, everything=everything)
    freed = 0
    if not dry:
        for f in todo:
            try:
                os.remove(f)
                freed += size[f]
            except FileNotFoundError:
                pass
    else:
        freed = sum(size[f] for f in todo)
    total = sum(size.values())
    return {'dir': str(paths.DECODED), 'files': len(files), 'total_mb': round(total / 1024 ** 2),
            'removed': len(todo), 'freed_mb': round(freed / 1024 ** 2), 'dry_run': dry}


def due() -> bool:
    """距上次自动清理超过一天"""
    try:
        return time.time() - paths.CLEAN_STAMP.stat().st_mtime > EVERY
    except FileNotFoundError:
        return True


def auto() -> dict | None:
    if not due():
        return None
    r = clean()
    paths.CLEAN_STAMP.parent.mkdir(parents=True, exist_ok=True)
    paths.CLEAN_STAMP.touch()
    return r
