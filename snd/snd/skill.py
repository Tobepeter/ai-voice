"""给 agent 的技能，照 seek 的做法分两层

装上的只是一层薄引导（skill/SKILL.md：什么时候用、先跑 snd skill show），完整用法留在仓库里由 skill show 打印，
改用法不用重装；长内容拆成 skill/topics/<主题>.md 按需取。本体写到 ~/.agents/skills/snd，Claude Code 软链过去；
文件里带版本标记，用来判断是不是旧了、是不是 snd 自己装的
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import sys
from pathlib import Path

from . import paths

NAME = 'snd'
HOME = Path.home()
DIR = HOME / '.agents/skills' / NAME
FILE = DIR / 'SKILL.md'
CLAUDE = HOME / '.claude/skills' / NAME
CLAUDE_LINK = f'../../.agents/skills/{NAME}'
MARK = re.compile(rf'<!-- {NAME}-skill (\S+) -->')


def content() -> tuple[str, str]:
    raw = (paths.SKILL / 'SKILL.md').read_text()
    version = hashlib.sha256(raw.encode()).hexdigest()[:12]
    end = raw.index('\n---', 3) + 4
    return version, f'{raw[:end]}\n<!-- {NAME}-skill {version} -->\n{raw[end:]}'


def topics() -> list[tuple[str, str, str]]:
    out = []
    for f in sorted((paths.SKILL / 'topics').glob('*.md')):
        lines = f.read_text().split('\n')
        out.append((f.stem, lines[0].lstrip('# ').strip(), lines[2].strip() if len(lines) > 2 else ''))
    return out


def guide(topic: str | None = None) -> str:
    ts = topics()
    if topic:
        names = [t[0] for t in ts]
        if topic not in names:
            raise SystemExit(f'没有主题 {topic}，可选：{"、".join(names)}')
        return (paths.SKILL / 'topics' / f'{topic}.md').read_text()
    text = (paths.SKILL / 'guide.md').read_text().rstrip()
    index = '\n'.join(f'- `{n}`：{title}，{summary}' for n, title, summary in ts)
    return f'{text}\n\n## 主题\n\n用 `snd skill show <主题>` 取\n\n{index}\n'


def state() -> str:
    """missing / current / outdated / foreign（同名但不是 snd 装的）"""
    if not FILE.exists():
        return 'missing'
    found = MARK.search(FILE.read_text())
    if not found:
        return 'foreign'
    return 'current' if found.group(1) == content()[0] else 'outdated'


def _link_state() -> str:
    if not os.path.lexists(CLAUDE):
        return 'missing'
    if CLAUDE.is_symlink() and (CLAUDE.parent / os.readlink(CLAUDE)).resolve() == DIR.resolve():
        return 'current'
    return 'foreign'


def install() -> list[str]:
    out = []
    st = state()
    if st == 'foreign':
        out.append(f'跳过 {FILE}：已有同名技能，不是 snd 装的')
    elif st == 'current':
        out.append(f'已是最新 {FILE}')
    else:
        DIR.mkdir(parents=True, exist_ok=True)
        FILE.write_text(content()[1])
        out.append(f"{'已安装' if st == 'missing' else '已更新'} {FILE}")
    if not (HOME / '.claude').exists():
        out.append('跳过 Claude Code：没装')
    else:
        ls = _link_state()
        if ls == 'foreign':
            out.append(f'跳过 {CLAUDE}：已有同名技能，不是 snd 装的')
        elif ls == 'current':
            out.append(f'已是最新 {CLAUDE}')
        else:
            CLAUDE.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(CLAUDE_LINK, CLAUDE)
            out.append(f'已链接 {CLAUDE} → {CLAUDE_LINK}')
    return out


def uninstall() -> list[str]:
    out = []
    if _link_state() == 'current':
        CLAUDE.unlink()
        out.append(f'已删除 {CLAUDE}')
    if state() in ('current', 'outdated'):
        shutil.rmtree(DIR)
        out.append(f'已删除 {DIR}')
    return out or ['没有 snd 装的技能']


def main(action='show', topic=None) -> int:
    if action == 'show':
        sys.stdout.write(guide(topic))
        return 0
    if action == 'install':
        print('\n'.join(install()))
        return 0
    print('\n'.join(uninstall()))
    return 0
