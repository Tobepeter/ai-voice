"""snd doctor：在当前进程里查，不经过后台，不自动安装

earshot 自己的检查（依赖、数据、模型、ffmpeg）之上，补 snd 这层：锁定版本、全局 HF 缓存、ogg 编码器、
Socket 目录、命令链接、技能、解码缓存大小。每一项不对都给补救命令
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

from . import clean, paths


def _item(name, ok, detail, fix=None, level='error'):
    return {'name': name, 'ok': ok, 'level': 'ok' if ok else level, 'detail': detail, 'fix': None if ok else fix}


def _encoders():
    try:
        out = subprocess.run(['ffmpeg', '-hide_banner', '-encoders'], capture_output=True, text=True,
                             timeout=5).stdout
        return {e for e in ('libvorbis', 'libopus', 'libmp3lame') if e in out}
    except Exception:
        return set()


def check(fetch=False) -> dict:
    if fetch:   # 显式要下载：去掉 snd 默认的离线开关
        os.environ.pop('EARSHOT_OFFLINE', None)
    from . import engine
    engine.setup()
    from earshot import doctor as ed
    items = []

    lk = paths.lock()
    sha, ver = paths.installed_sha(), paths.earshot_version()
    items.append(_item('earshot 版本', sha == lk.get('sha') and ver == lk.get('version'),
                       f"装的 {ver} @ {(sha or '?')[:7]}，锁定 {lk.get('version')} @ {lk.get('sha', '?')[:7]}",
                       'python3 snd/install.py'))

    r = ed.check(fetch_missing=fetch)
    probs = r.get('problems') or []
    items.append(_item('earshot 自检', not probs, '；'.join(probs) or '依赖、数据、ffmpeg 都在',
                       'snd doctor --fetch（缺模型时）；缺依赖时 python3 snd/install.py'))
    miss = [m for m, ok in (r.get('models_cached') or {}).items() if not ok]
    items.append(_item('听声音的模型', not miss,
                       f"{paths.hf_cache()}：" + ('两个都在' if not miss else '缺 ' + '、'.join(miss)),
                       'snd doctor --fetch（约 1.1 GB；慢就先 export HF_ENDPOINT=https://hf-mirror.com HF_HUB_DISABLE_XET=1）'))

    enc = _encoders()
    items.append(_item('ffmpeg 编码器', 'libvorbis' in enc, '有 ' + ('、'.join(sorted(enc)) or '无'),
                       '要 .ogg 就换带 libvorbis 的 ffmpeg；不换的话用 wav 或 --format opus', level='warn'))

    try:
        paths.RUN.mkdir(parents=True, exist_ok=True)
        ok = os.access(paths.RUN, os.W_OK)
    except OSError:
        ok = False
    items.append(_item('后台目录', ok, str(paths.RUN), f'检查 {paths.RUN} 的权限'))

    link = shutil.which('snd')
    target = os.path.realpath(link) if link else None
    want = str(paths.ROOT.parent / 'bin/snd')
    items.append(_item('snd 命令', target == want, target or '不在 PATH 里',
                       f'ln -sf {want} ~/.local/bin/snd', level='warn'))

    from . import skill
    st = skill.state()
    items.append(_item('agent 技能', st == 'current', {'current': '已是最新', 'outdated': '版本旧了',
                                                        'missing': '没装', 'foreign': '同名技能不是 snd 装的'}[st],
                       'snd skill install', level='warn'))

    files = clean.scan()
    mb = round(sum(s for _, s, _ in files) / 1024 ** 2)
    big = mb > clean.MAX_GB * 1024
    items.append(_item('解码缓存', not big, f'{len(files)} 个文件 {mb} MB（{paths.DECODED}）', 'snd clean',
                       level='warn'))

    ok = all(i['ok'] or i['level'] == 'warn' for i in items)
    return {'ok': ok, 'items': items, 'fetched': r.get('fetched')}


def main(fetch=False, as_json=False) -> int:
    r = check(fetch)
    if as_json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0 if r['ok'] else 1
    for i in r['items']:
        mark = {'ok': '✓', 'warn': '!', 'error': '✗'}[i['level']]
        print(f"{mark} {i['name']}：{i['detail']}")
        if i['fix']:
            print(f"    → {i['fix']}")
    print('没问题' if r['ok'] else '有问题，按上面的 → 处理')
    sys.stdout.flush()
    return 0 if r['ok'] else 1
