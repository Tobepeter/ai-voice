"""earshot 实验共用：模型固定从全局 HF 缓存读，不联网下载

跑在 earshot 的实验环境里（.temp/playground/earshot/.venv，earshot 从 work/git-proj/earshot 装），不在主 .venv
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'data/outputs/sound'

os.environ.setdefault('EARSHOT_OFFLINE', '1')

import earshot.config as _config  # noqa: E402

_config.HF_CACHE = os.environ.get('HF_HUB_CACHE') or os.path.join(
    os.environ.get('HF_HOME') or os.path.expanduser('~/.cache/huggingface'), 'hub')

from earshot import api  # noqa: E402,F401


def rel(p) -> str:
    """相对工程根目录的路径，写进结果给看板用"""
    return str(Path(p).resolve().relative_to(ROOT))


def save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1))
