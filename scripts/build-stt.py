#!/usr/bin/env python3
"""构建本机命令包并安装软链接；不安装依赖或下载模型"""
from __future__ import annotations

import hashlib
import json
import shlex
import shutil
import subprocess
import tempfile
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build_id(package, settings, recipe):
    manifest = dict(settings=settings, recipe=hashlib.sha256(recipe.read_bytes()).hexdigest(), files={})
    for path in sorted(package.rglob('*')):
        if path.is_file():
            manifest['files'][path.relative_to(package).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    encoded = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(encoded).hexdigest()[:16]


def main():
    python = ROOT / ".venv/bin/python"
    mlx = ROOT / ".temp/playground/mlx-stt/.venv/bin/python"
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("缺少 ffmpeg，请自行准备")
    for interpreter, modules in [(python, ["funasr", "torch", "sherpa_onnx", "soundfile", "opencc"]),
                                 (mlx, ["mlx_audio", "mlx", "soundfile", "opencc"])]:
        if not interpreter.is_file():
            raise RuntimeError(f"缺少 Python 环境：{interpreter}")
        check = subprocess.run([str(interpreter), "-c",
            "import importlib.util,sys; missing=[m for m in sys.argv[1:] if importlib.util.find_spec(m) is None]; "
            "print(', '.join(missing)); sys.exit(bool(missing))", *modules], capture_output=True, text=True)
        if check.returncode:
            raise RuntimeError(f"{interpreter} 缺少依赖：{check.stdout.strip()} {check.stderr.strip()}")
    target = ROOT / "dist/stt"
    link = Path.home() / ".local/bin/stt"
    if (link.exists() or link.is_symlink()) and (not link.is_symlink() or link.resolve() != target):
        raise RuntimeError(f"拒绝覆盖已有命令：{link}")
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="stt-build-") as folder:
        stage = Path(folder)
        package = stage / "ai_voice"
        shutil.copytree(ROOT / "src/ai_voice", package, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        # Build resources are fixed; no dependency on test data at runtime.
        shutil.copy2(ROOT / "data/input/zh-clean-001.wav", package / "command/warmup.wav")
        settings = dict(python=str(python), mlx_python=str(mlx), ffmpeg=ffmpeg)
        settings["build"] = build_id(package, settings, Path(__file__))
        (package / "command/build_config.py").write_text("CONFIG = " + repr(settings) + "\n")
        (stage / "__main__.py").write_text("from ai_voice.command.cli import main\nmain()\n")
        archive = target.with_suffix(".new")
        # Shell preamble gives an actionable error even when the pinned Python disappears.
        zipapp.create_archive(stage, target=archive, compressed=True)
        preamble = ("#!/bin/sh\n" + f"[ -x {shlex.quote(str(python))} ] || {{ echo 'stt: 缺少构建时约定的 Python 环境，请自行准备后重新构建' >&2; exit 1; }}\n"
                    + f"exec {shlex.quote(str(python))} \"$0\" \"$@\"\n").encode()
        archive.write_bytes(preamble + archive.read_bytes())
        archive.chmod(0o755)
        archive.replace(target)
    link.parent.mkdir(parents=True, exist_ok=True)
    if not link.is_symlink():
        link.symlink_to(target)
    print(f"已构建 {target} ({target.stat().st_size / 1024:.0f} KiB)")
    print(f"已链接 {link} -> {target}")
    print("使用 stt --help；重新构建后若后台已运行，请先 stt stop")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        raise SystemExit(f"构建失败：{error}")
