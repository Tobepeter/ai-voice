#!/usr/bin/env python3
"""构建 stt：默认是自带 Python 和 FFmpeg 的独立版，复制安装；--dev 是用工程环境的开发版。不安装依赖、不下载模型"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shlex
import shutil
import subprocess
import os
import tempfile
import time
import urllib.request
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# 后处理快照：整理流程代码、提示词和规则配置、LoRA；4B 模型只记路径
POSTPROCESS_CODE = ["pipeline.py", "chunking.py", "guard.py", "materials.py", "scoring.py", "rules.py", "itn.py", "screen_fix.py"]
POSTPROCESS_CONF = ["prompt.txt", "prompt-lora.txt", "fewshot.yaml", "rules.yaml", "prompt-screen.txt", "screen-fewshot.yaml"]
POSTPROCESS_MODEL = "qwen3.5-4b-4bit"
POSTPROCESS_LORA = "data/models/postprocess-lora/qwen3.5-4b-v2-step300"
WARMUP = "data/input/zh-clean-001.wav"
# 按文件加载：系统 Python 没有项目依赖，也不能跑到 ai_voice 包的 __init__
_spec = importlib.util.spec_from_file_location("stt_hints", ROOT / "src/ai_voice/command/hints.py")
hints = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hints)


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


def probe(interpreter, modules):
    """返回缺的模块；解释器本身跑不起来时抛 OSError"""
    check = subprocess.run([str(interpreter), "-c",
        "import importlib.util,sys; missing=[m for m in sys.argv[1:] if importlib.util.find_spec(m) is None]; "
        "print(', '.join(missing)); sys.exit(bool(missing))", *modules], capture_output=True, text=True)
    if check.returncode and not check.stdout.strip():
        raise OSError(check.stderr.strip()[-300:] or f"退出码 {check.returncode}")
    return check.stdout.strip().split(", ") if check.returncode else []


VAD = ["onnxruntime", "kaldi_native_fbank", "yaml", "soundfile"]
EXTRA = ("nano", "sherpa")


def preflight(python, mlx, ffmpeg, extra=()):
    """一次查完，返回 [(缺什么, 怎么修)]，免得修一个报一个。默认只带 Qwen，只查 MLX 环境；
    extra 里有 nano / sherpa 时才查主环境"""
    problems = [] if ffmpeg else [("缺少 FFmpeg", "brew install ffmpeg")]
    environments = [("python.mlx", mlx, ["mlx_audio", "mlx", "opencc", *VAD])]
    if extra:
        environments.insert(0, ("python.main", python, ["funasr", "torch", "sherpa_onnx", "opencc", *VAD]))
    for identity, interpreter, modules in environments:
        setup = hints.at_root(hints.ENV_SETUP[identity])
        if not interpreter.is_file():
            problems.append((f"缺少 Python 环境：{interpreter}", setup))
            continue
        try:
            problems += [(f"{interpreter} 缺少模块 {name}", hints.install(identity, interpreter, name))
                         for name in probe(interpreter, modules)]
        except OSError as error:
            problems.append((f"Python 环境不可用：{interpreter}（{error}）", setup))
    if not (ROOT / WARMUP).is_file():
        problems.append((f"缺少预热录音：{WARMUP}", hints.at_root(".venv/bin/python scripts/download_materials.py --only zh-clean-001")))
    if any("uv " in fix for _, fix in problems) and not shutil.which("uv"):
        problems.insert(0, ("缺少 uv", "brew install uv"))
    return problems


def describe(problems):
    """同一条命令能修的合并成一条，按需要执行的先后列出来"""
    fixes = {}
    for what, fix in problems:
        fixes.setdefault(fix, []).append(what)
    lines = [f"环境还没准备好，按顺序处理完再运行 {hints.BUILD}（模型下载见 stt check 的 hint）"]
    for index, (fix, what) in enumerate(fixes.items(), 1):
        lines += [f"{index}. " + "；".join(what), f"   {fix}"]
    return "\n".join(lines)


def chosen(value):
    """--models 的值：逗号分隔，必须带 qwen，其他只能是 nano、sherpa"""
    names = [name.strip() for name in value.split(",") if name.strip()]
    unknown = [name for name in names if name not in ("qwen", *EXTRA)]
    if unknown or "qwen" not in names:
        raise RuntimeError(f"--models 只能是 qwen 加上 {'、'.join(EXTRA)}，现在是 {value}")
    return list(dict.fromkeys(names))


VERSION = "0.1.4"
BUNDLE_ENV = ".temp/build/stt-env"
BUNDLE_NAME = f"stt-{VERSION}-macos-arm64"
INSTALL = Path.home() / ".local/share/stt"
LAUNCHER_MARK = "# stt launcher (ai-voice)"
# PyInstaller 看不到的动态导入：模型按名字加载、后处理快照代码从数据目录导入
HIDDEN = ["yaml", "pypinyin", "opencc", "mlx_lm.models.cache", "mlx_lm.sample_utils", "kaldi_native_fbank", "onnxruntime"]
# mlx 的原生扩展初始化时会导入 mlx._reprlib_fix 这类小模块，静态分析看不到，整包收进来
COLLECT = ["ai_voice", "mlx", "mlx_audio.stt.models.qwen3_asr", "mlx_lm"]
DATA = ["opencc", "pypinyin", "mlx_audio"]
EXCLUDE = ["torch", "torchaudio", "gradio", "pandas", "matplotlib", "tkinter", "IPython", "funasr", "sherpa_onnx"]


def bundle_env():
    """独立版的打包环境：按 configs/stt-bundle-requirements.txt 装，已经装好时几秒就过"""
    env = ROOT / BUNDLE_ENV
    if not shutil.which("uv"):
        raise RuntimeError("缺少 uv：brew install uv")
    if not (env / "bin/python").is_file():
        subprocess.run(["uv", "venv", "-q", "--python", "3.12", str(env)], check=True)
    subprocess.run(["uv", "pip", "install", "-q", "--python", str(env / "bin/python"), "-r",
                    str(ROOT / "configs/stt-bundle-requirements.txt")], check=True)
    return env / "bin/python"


def home_relative(path):
    """模型路径换成 ~ 开头，装到别人机器上按对方的用户目录找"""
    if not path:
        return path
    try:
        return "~/" + Path(path).relative_to(Path.home()).as_posix()
    except ValueError:
        return path


# 独立版带的 FFmpeg：官方源码，不开 --enable-gpl，所以是 LGPL；只开解码要的部分，只依赖系统自带的库
FFMPEG = dict(version="9.0.2", sha256="8c3850283eb25fa026482078a04051e0be17347b09ef81a0849bec15a96e002e",
              url="https://ffmpeg.org/releases/ffmpeg-{version}.tar.xz")
FFMPEG_CONFIGURE = [
    "--cc=clang", "--enable-static", "--disable-shared", "--disable-autodetect", "--enable-zlib",
    "--disable-everything", "--disable-doc", "--disable-debug", "--disable-network",
    "--disable-ffplay", "--disable-ffprobe", "--disable-avdevice", "--disable-swscale",
    "--enable-protocol=file,pipe", "--enable-demuxers", "--enable-parsers", "--enable-decoders",
    "--enable-muxer=wav", "--enable-encoder=pcm_s16le", "--enable-filter=aresample,aformat,anull,atrim",
]


def static_ffmpeg():
    """源码版本和编译选项不变就复用上次编好的（在 .temp/build 下），变了才重新编，约 1 分钟"""
    key = hashlib.sha256(json.dumps([FFMPEG, FFMPEG_CONFIGURE]).encode()).hexdigest()[:12]
    target = ROOT / f".temp/build/ffmpeg-{FFMPEG['version']}-{key}"
    if (target / "ffmpeg").is_file():
        return target
    if not shutil.which("clang") or not shutil.which("make"):
        raise RuntimeError("编译 FFmpeg 要 clang 和 make，先运行 xcode-select --install")
    tarball = ROOT / f".temp/build/ffmpeg-src/ffmpeg-{FFMPEG['version']}.tar.xz"
    if not tarball.is_file() or hashlib.sha256(tarball.read_bytes()).hexdigest() != FFMPEG["sha256"]:
        tarball.parent.mkdir(parents=True, exist_ok=True)
        print(f"下载 FFmpeg {FFMPEG['version']} 源码")
        partial = tarball.with_suffix(".part")
        urllib.request.urlretrieve(FFMPEG["url"].format(**FFMPEG), partial)
        if hashlib.sha256(partial.read_bytes()).hexdigest() != FFMPEG["sha256"]:
            raise RuntimeError(f"FFmpeg 源码的 sha256 对不上，没有使用：{partial}")
        partial.replace(tarball)
    print(f"编译 FFmpeg {FFMPEG['version']}（LGPL，只带解码）")
    with tempfile.TemporaryDirectory(prefix="stt-ffmpeg-") as folder:
        subprocess.run(["tar", "-xf", str(tarball), "-C", folder], check=True)
        source = Path(folder) / f"ffmpeg-{FFMPEG['version']}"
        env = dict(os.environ, MACOSX_DEPLOYMENT_TARGET="13.0")
        log = ROOT / ".temp/build/ffmpeg-build.log"
        with log.open("w") as output:
            for step in (["./configure", *FFMPEG_CONFIGURE], ["make", f"-j{os.cpu_count() or 4}", "ffmpeg"]):
                if subprocess.run(step, cwd=source, env=env, stdout=output, stderr=subprocess.STDOUT).returncode:
                    raise RuntimeError(f"FFmpeg 编译失败，见 {log}")
        staging = target.with_name(target.name + ".new")
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True)
        shutil.copy2(source / "ffmpeg", staging / "ffmpeg")
        shutil.copy2(source / "COPYING.LGPLv2.1", staging / "COPYING.LGPLv2.1")
        (staging / "SOURCE.txt").write_text(
            f"FFmpeg {FFMPEG['version']}，LGPL 2.1 或更高\n源码 {FFMPEG['url'].format(**FFMPEG)}\nsha256 {FFMPEG['sha256']}\n"
            f"编译选项 {' '.join(FFMPEG_CONFIGURE)}\n")
        staging.rename(target)
    return target


def bundle(install):
    """独立版：PyInstaller onedir，自带解释器和依赖，不引用工程里的任何路径；只带 Qwen，模型从标准缓存读"""
    started = time.perf_counter()
    if not (ROOT / WARMUP).is_file():
        raise RuntimeError(describe([(f"缺少预热录音：{WARMUP}", hints.at_root(".venv/bin/python scripts/download_materials.py --only zh-clean-001"))]))
    python = bundle_env()
    ffmpeg = static_ffmpeg()
    work = ROOT / ".temp/build"
    output = ROOT / "dist/bundle"
    with tempfile.TemporaryDirectory(prefix="stt-bundle-") as folder:
        stage = Path(folder)
        package = stage / "ai_voice"
        shutil.copytree(ROOT / "src/ai_voice", package, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copy2(ROOT / WARMUP, package / "command/warmup.wav")
        snapshot = snapshot_postprocess(python)
        if snapshot:
            shutil.copytree(ROOT / "dist/stt-postprocess", stage / "postprocess")
            snapshot.update(code="@bundle/postprocess/code", configs="@bundle/postprocess/configs",
                            adapter="@bundle/postprocess/lora" if snapshot["adapter"] else None, model=home_relative(snapshot["model"]))
        settings = dict(kind="bundle", models=["qwen"], ffmpeg="@bundle/ffmpeg/ffmpeg", postprocess=snapshot, version=VERSION)
        settings["build"] = build_id(package, settings, Path(__file__))
        (package / "command/build_config.py").write_text("CONFIG = " + repr(settings) + "\n")
        entry = stage / "stt_main.py"
        # 依赖里有人用 multiprocessing（资源追踪进程），打包后它会用 -c 参数重新启动程序本身，
        # freeze_support 先把这类启动接走，不让它落到我们的命令解析
        entry.write_text("import multiprocessing\nmultiprocessing.freeze_support()\n"
                         "from ai_voice.command.cli import main\nmain()\n")
        command = [str(python), "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN", "--onedir", "--name", "stt",
                   "--distpath", str(output), "--workpath", str(work / "work"), "--specpath", str(work), "--paths", str(stage),
                   "--add-data", f"{package / 'command/warmup.wav'}:ai_voice/command"]
        command += ["--add-binary", f"{ffmpeg / 'ffmpeg'}:ffmpeg", "--add-data", f"{ffmpeg / 'COPYING.LGPLv2.1'}:ffmpeg",
                    "--add-data", f"{ffmpeg / 'SOURCE.txt'}:ffmpeg"]
        if snapshot:
            command += ["--add-data", f"{stage / 'postprocess'}:postprocess"]
        for name in HIDDEN:
            command += ["--hidden-import", name]
        for name in COLLECT:
            command += ["--collect-submodules", name]
        for name in DATA:
            command += ["--collect-data", name]
        command += ["--collect-binaries", "mlx", "--collect-data", "mlx"]
        for name in EXCLUDE:
            command += ["--exclude-module", name]
        subprocess.run([*command, str(entry)], check=True, cwd=stage)
    folder = output / "stt"
    (folder / "manifest.json").write_text(json.dumps(dict(
        name="stt", version=VERSION, build=settings["build"], platform="macos-arm64", models=settings["models"],
        ffmpeg=dict(version=FFMPEG["version"], license="LGPL-2.1-or-later", path="_internal/ffmpeg/ffmpeg"),
        schema_version=dict(check=2, status=1, http="v1")), ensure_ascii=False, indent=2) + "\n")
    archive = ROOT / f"dist/{BUNDLE_NAME}.zip"
    archive.unlink(missing_ok=True)
    # onedir 里有符号链接，用 ditto 打包，zip 命令会把它们变成重复文件
    subprocess.run(["ditto", "-c", "-k", "--keepParent", str(folder), str(archive)], check=True)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_name(archive.name + ".sha256").write_text(f"{digest}  {archive.name}\n")
    size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file() and not p.is_symlink())
    print(f"已构建独立版 {folder}（{size / 1024 ** 2:.0f} MB），压缩包 {archive.name}（{archive.stat().st_size / 1024 ** 2:.0f} MB），"
          f"用时 {time.perf_counter() - started:.0f} 秒")
    if install:
        install_bundle(folder)


def install_bundle(folder):
    """复制到 ~/.local/share/stt，~/.local/bin/stt 换成一小段启动脚本（不是软链接）；只替换我们自己装的东西"""
    link = Path.home() / ".local/bin/stt"
    ours = link.is_symlink() and link.resolve() == (ROOT / "dist/stt").resolve()
    if link.exists() and not link.is_symlink():
        ours = LAUNCHER_MARK in link.read_text(errors="ignore")
    if (link.exists() or link.is_symlink()) and not ours:
        raise RuntimeError(f"拒绝覆盖已有命令：{link}")
    staging = INSTALL.with_name(INSTALL.name + ".new")
    shutil.rmtree(staging, ignore_errors=True)
    shutil.copytree(folder, staging, symlinks=True)
    shutil.rmtree(INSTALL, ignore_errors=True)
    staging.rename(INSTALL)
    link.parent.mkdir(parents=True, exist_ok=True)
    link.unlink(missing_ok=True)
    link.write_text(f"#!/bin/sh\n{LAUNCHER_MARK}\nexec {shlex.quote(str(INSTALL / 'stt'))} \"$@\"\n")
    link.chmod(0o755)
    print(f"已安装到 {INSTALL}，命令 {link}；后台已运行时先 stt stop")


def main(argv=None):
    import argparse
    cli = argparse.ArgumentParser(description="构建 stt。默认构建自带 Python 的独立版（约 1 分钟）并安装到 ~/.local/share/stt；"
                                              "--dev 构建用工程环境的开发版，几秒完成")
    cli.add_argument("--no-install", action="store_true", help="只构建独立版和 zip（比如发布用），不复制到 ~/.local/share/stt")
    cli.add_argument("--dev", action="store_true", help="构建开发版到 dist/stt：用工程里的 Python 环境，几秒完成，不动 ~/.local/bin/stt")
    cli.add_argument("--models", default="qwen", help="开发版带哪些识别模型，逗号分隔，默认只有 qwen；nano、sherpa 要用主环境")
    args = cli.parse_args(argv)
    if not args.dev:
        return bundle(not args.no_install)
    models = chosen(args.models)
    extra = [name for name in models if name != "qwen"]
    python = ROOT / ".venv/bin/python"
    mlx = ROOT / ".temp/playground/mlx-stt/.venv/bin/python"
    ffmpeg = shutil.which("ffmpeg")
    problems = preflight(python, mlx, ffmpeg, extra)
    if problems:
        raise RuntimeError(describe(problems))
    target = ROOT / "dist/stt"
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="stt-build-") as folder:
        stage = Path(folder)
        package = stage / "ai_voice"
        shutil.copytree(ROOT / "src/ai_voice", package, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        # Build resources are fixed; no dependency on test data at runtime.
        shutil.copy2(ROOT / WARMUP, package / "command/warmup.wav")
        # 后台、Qwen 和整理都用 MLX 环境；只有带了 nano / sherpa 才用到主环境
        settings = dict(kind="dev", version=VERSION, python=str(mlx), workers=dict(qwen=str(mlx), tidy=str(mlx), **{name: str(python) for name in extra}),
                        models=models, ffmpeg=ffmpeg, postprocess=snapshot_postprocess(mlx))
        settings["build"] = build_id(package, settings, Path(__file__))
        (package / "command/build_config.py").write_text("CONFIG = " + repr(settings) + "\n")
        (stage / "__main__.py").write_text("from ai_voice.command.cli import main\nmain()\n")
        archive = target.with_suffix(".new")
        # Shell preamble gives an actionable error even when the pinned Python disappears.
        zipapp.create_archive(stage, target=archive, compressed=True)
        preamble = ("#!/bin/sh\n" + f"[ -x {shlex.quote(str(mlx))} ] || {{ echo 'stt: 缺少构建时约定的 Python 环境，请自行准备后重新构建' >&2; exit 1; }}\n"
                    + f"exec {shlex.quote(str(mlx))} \"$0\" \"$@\"\n").encode()
        archive.write_bytes(preamble + archive.read_bytes())
        archive.chmod(0o755)
        archive.replace(target)
    print(f"已构建开发版 {target} ({target.stat().st_size / 1024:.0f} KiB)，模型：{'、'.join(models)}")
    print(f"直接运行 {target}；它和 ~/.local/bin/stt 共用一个后台，谁先起的就用谁的，要用这份的代码先 stt stop")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        raise SystemExit(f"构建失败：{error}")
