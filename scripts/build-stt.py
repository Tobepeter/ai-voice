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
# 后处理快照：整理流程代码、提示词和规则配置、LoRA；4B 模型只记路径
POSTPROCESS_CODE = ["pipeline.py", "chunking.py", "guard.py", "materials.py", "scoring.py", "rules.py", "itn.py", "screen_fix.py"]
POSTPROCESS_CONF = ["prompt.txt", "prompt-lora.txt", "fewshot.yaml", "rules.yaml", "prompt-screen.txt", "screen-fewshot.yaml"]
POSTPROCESS_MODEL = "qwen3.5-4b-4bit"
POSTPROCESS_LORA = "data/models/postprocess-lora/qwen3.5-4b-v2-step300"


def snapshot_postprocess(mlx):
    """复制到 dist/stt-postprocess/，返回写进构建配置的路径；模型、LoRA 或 mlx-lm 缺失时 --tidy 不可用，规则层照常可用；
    整理代码或配置本身不全时不做快照，后处理整体不可用"""
    sources = [ROOT / "scripts/research/postprocess" / n for n in POSTPROCESS_CODE] + [ROOT / "configs/postprocess" / n for n in POSTPROCESS_CONF]
    if not all(path.is_file() for path in sources):
        print("提示：缺少后处理代码或配置，构建后 stt tidy、stt rules、--tidy、--rules 不可用")
        return None
    target = ROOT / "dist/stt-postprocess"
    if target.exists():
        shutil.rmtree(target)
    for folder, names, source in (("code", POSTPROCESS_CODE, ROOT / "scripts/research/postprocess"),
                                  ("configs", POSTPROCESS_CONF, ROOT / "configs/postprocess")):
        (target / folder).mkdir(parents=True)
        for name in names:
            shutil.copy2(source / name, target / folder / name)
    model = adapter = None
    models = ROOT / "data/outputs/postprocess/models.json"
    if models.is_file():
        row = {r["name"]: r for r in json.loads(models.read_text())}.get(POSTPROCESS_MODEL)
        if row and Path(row["path"]).is_dir():
            model = row["path"]
    if (ROOT / POSTPROCESS_LORA / "adapters.safetensors").is_file():
        shutil.copytree(ROOT / POSTPROCESS_LORA, target / "lora")
        adapter = str(target / "lora")
    # 只查包在不在，不真的导入（导入 mlx-lm 要 1.5 秒左右）
    has_mlx_lm = subprocess.run([str(mlx), "-c", "import importlib.util as u, sys; sys.exit(not all(u.find_spec(m) for m in ('mlx_lm', 'yaml')))"],
                                capture_output=True).returncode == 0
    # 屏幕纠错的读音校验要用 pypinyin；缺了只跳过纠错，整理照常
    has_pinyin = subprocess.run([str(mlx), "-c", "import importlib.util as u, sys; sys.exit(not u.find_spec('pypinyin'))"],
                                capture_output=True).returncode == 0
    if not has_pinyin:
        print("提示：MLX 环境缺少 pypinyin，构建后带屏幕上下文整理时跳过屏幕纠错")
    if not (model and adapter and has_mlx_lm):
        print("提示：缺少" + "、".join(x for x, ok in (("4B 整理模型", model), ("LoRA", adapter), ("MLX 环境里的 mlx-lm", has_mlx_lm)) if not ok)
              + "，构建后 --tidy 不可用，规则层照常可用")
    digest = hashlib.sha256()
    for path in sorted(target.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(target).as_posix().encode() + hashlib.sha256(path.read_bytes()).digest())
    return dict(code=str(target / "code"), configs=str(target / "configs"), model=model if has_mlx_lm else None,
                adapter=adapter, screen=has_pinyin, hash=digest.hexdigest()[:16])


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
        settings = dict(python=str(python), mlx_python=str(mlx), ffmpeg=ffmpeg, postprocess=snapshot_postprocess(mlx))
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
