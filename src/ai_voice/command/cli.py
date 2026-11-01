from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .runtime import Failure, config, file_lock, initialize, paths, probe, request


def ensure_server():
    initialize()
    with file_lock(paths()[1] / "startup.lock", timeout=3):
        state = probe()
        if state:
            if state["build"] != config()["build"]:
                raise Failure("后台仍是旧构建，请先运行 stt stop")
            return
        archive = str(Path(sys.argv[0]).resolve())
        # Only a built archive is a supported launch entry.
        if not archive.endswith("/stt"):
            raise Failure("请使用构建后的 stt 命令")
        with (paths()[1] / "daemon.log").open("wb") as log:
            process = subprocess.Popen(
                [sys.executable, archive, "_daemon"], start_new_session=True,
                stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=paths()[1],
            )
        end = time.monotonic() + 8
        while time.monotonic() < end:
            if probe():
                return
            if process.poll() is not None:
                raise Failure(f"后台启动失败，见 {paths()[1] / 'daemon.log'}")
            time.sleep(0.05)
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        raise Failure("后台启动超时", 4)


def parser():
    cli = argparse.ArgumentParser(prog="stt", description="本机语音转文字，默认 Qwen；依赖和模型需自行准备")
    cli.add_argument("--version", action="version", version="stt 0.1.0")
    commands = cli.add_subparsers(dest="command")
    for name, help_text in [("transcribe", "转写音频文件"), ("warmup", "加载模型并预热")]:
        sub = commands.add_parser(name, help=help_text, description=help_text)
        if name == "transcribe":
            sub.add_argument("audio", type=Path, help="WAV / MP3 等 FFmpeg 支持的音频")
            sub.add_argument("--hotword", action="append", default=[], help="专有词，可重复指定；sherpa 不支持")
            sub.add_argument("--raw", action="store_true", help="保留原始字形，默认输出简体")
            sub.add_argument("--system-prompt", metavar="TEXT", help="系统提示词，最多 6000 字符；仅 qwen 支持，其他模型报错")
            sub.add_argument("--context-stdin", action="store_true", help="从 stdin 读取上下文 JSON（v1）；仅 qwen 支持，其他模型报错；数据无效时回退")
        else:
            sub.add_argument("--idle-timeout", type=int, metavar="SECONDS",
                             help="空闲保留秒数：正整数或 -1（不自动退出）；省略沿用当前设置，新后台默认 900")
        sub.add_argument("--model", choices=["qwen", "nano", "sherpa"], default="qwen")
        sub.add_argument("--json", action="store_true", help="输出 JSON，包含分项耗时")
    for name, help_text in [("status", "查看后台状态，不自动启动"), ("stop", "停止后台；忙时当前任务结束后退出"),
                            ("temp-dir", "返回固定托管目录"), ("clean", "清空托管目录，不判断文件是否在用")]:
        sub = commands.add_parser(name, help=help_text)
        if name in ("status", "stop"):
            sub.add_argument("--json", action="store_true", help="输出 JSON（默认行为）" if name == "status" else "输出 JSON")
    check = commands.add_parser("check", help="只读环境检查，默认输出 JSON，不启动模型")
    check.add_argument("--model", choices=["all", "qwen", "nano", "sherpa"], default="all", help="检查范围，默认全部")
    check.add_argument("--json", action="store_true", help="输出 JSON（默认行为）")
    logs = commands.add_parser("logs", help="读取后台日志，不启动后台")
    logs.add_argument("--tail", type=int, default=100, metavar="N", help="末尾行数，1～1000，默认 100")
    logs.add_argument("--json", action="store_true", help="输出结构化日志结果")
    logs.add_argument("--path", action="store_true", help="只输出日志路径")
    commands.add_parser("info", help="输出版本、构建和路径信息 JSON，不启动后台")
    helper = commands.add_parser("help", help="查看帮助，也支持 --help")
    helper.add_argument("topic", nargs="?", choices=["transcribe", "warmup", "status", "stop", "temp-dir", "clean", "check", "info", "logs"])
    return cli


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "_daemon":
        from .server import main as serve
        serve()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "_worker":
        from .worker import main as work
        work(sys.argv[2])
        return
    cli = parser()
    args = cli.parse_args()
    if not args.command:
        cli.print_help()
        return
    if args.command == "help":
        cli.parse_args(([args.topic] if args.topic else []) + ["--help"])
    try:
        started = time.perf_counter()
        if args.command in ("info", "status", "logs"):
            from . import diagnostics
            if args.command == "logs":
                if not 1 <= args.tail <= 1000:
                    cli.error("--tail 必须在 1～1000 之间")
                if args.path:
                    print(paths()[1] / "daemon.log")
                    return
                report = diagnostics.logs(args.tail)
                if not args.json:
                    print("\n".join(report["lines"]) if report["exists"] else report["message"])
                    sys.exit(0 if report["ok"] else 1)
            else:
                report = diagnostics.info() if args.command == "info" else diagnostics.status()
            print(json.dumps(report, ensure_ascii=False, indent=2))
            sys.exit(0 if report.get("ok", True) else 1)
        if args.command == "check":
            from .check import inspect
            report = inspect(args.model)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            sys.exit(0 if report["ok"] else 1)
        if args.command == "temp-dir":
            print(initialize()[2])
            return
        if args.command == "clean":
            folder = initialize()[2]
            for child in folder.iterdir():
                if child.is_symlink() or not child.is_dir():
                    child.unlink(missing_ok=True)
                else:
                    shutil.rmtree(child)
            print(f"已清空 {folder}")
            return
        if args.command == "stop":
            state = probe()
            if not state:
                result = dict(accepted=True, stopped=True, deferred=False, state="not_running", message="后台未运行")
            else:
                result = request({"action": "stop"}, timeout=3)
                if not result.get("deferred"):
                    end = time.monotonic() + 3
                    while paths()[1].joinpath("daemon.sock").exists() and time.monotonic() < end:
                        time.sleep(0.05)
                    stopped = not paths()[1].joinpath("daemon.sock").exists()
                    result.update(stopped=stopped, state="not_running" if stopped else "stopping",
                                  message="后台已停止" if stopped else "已请求停止，后台正在退出")
            print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else result["message"])
            return
        payload = dict(action=args.command, model=args.model)
        if args.command == "warmup" and args.idle_timeout is not None:
            if args.idle_timeout != -1 and args.idle_timeout <= 0:
                cli.error("--idle-timeout 必须是正整数或 -1")
            payload["idle_timeout_seconds"] = args.idle_timeout
        if args.command == "transcribe":
            audio = args.audio.expanduser().resolve()
            if not audio.is_file():
                raise Failure(f"音频文件不存在：{audio}")
            if args.model == "sherpa" and args.hotword:
                raise Failure("sherpa 不支持热词")
            payload.update(audio=str(audio), hotwords=list(dict.fromkeys(args.hotword)), raw=args.raw)
            from .prompts import read_context, validate_system_prompt
            validate_system_prompt(args.system_prompt, args.model)
            if args.context_stdin and args.model != 'qwen':
                raise Failure("--context-stdin 当前仅支持 qwen", 2)
            if args.system_prompt is not None:
                payload["system_prompt"] = args.system_prompt
            if args.context_stdin:
                context, reason = read_context(sys.stdin.buffer)
                payload.update(context=context, context_reason=reason, context_requested=True)
        ensure_server()
        result = request(payload)
        result["total_seconds"] = time.perf_counter() - started
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "transcribe":
            print(result["text"])
        elif result.get("state") == "warming":
            print(result["message"])
        elif result.get("state") == "stopping":
            print("预热完成；已按停止请求退出保留状态，后台正在释放")
        else:
            print(f"{args.model} 已就绪 · 本次 {result['total_seconds']:.2f} 秒")
    except (Failure, OSError, ValueError) as error:
        print(f"stt: {error}", file=sys.stderr)
        sys.exit(getattr(error, "code", 1))
    except KeyboardInterrupt:
        print("stt: 已断开等待；后台任务会完成或超时", file=sys.stderr)
        sys.exit(130)
