from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .runtime import Failure, PORT, bundled, config, file_lock, initialize, launcher, paths, probe, request, shared, stream_options, warmup_choice, GROUPS


def ensure_server(port=None, idle_timeout=None):
    initialize()
    with file_lock(paths()[1] / "startup.lock", timeout=3):
        state = probe()
        if state:
            shared(state)
            return
        # Only a built archive is a supported launch entry.
        if not bundled() and not str(Path(sys.argv[0]).resolve()).endswith("/stt"):
            raise Failure("请使用构建后的 stt 命令")
        # 业务日志由后台独占写入，第三方原始输出只在前台运行时留在终端
        process = subprocess.Popen(
            [*launcher(), "_daemon", str(port or PORT), *([] if idle_timeout is None else [str(idle_timeout)])],
            start_new_session=True, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=paths()[1],
        )
        end = time.monotonic() + 8
        while time.monotonic() < end:
            if probe():
                return
            if process.poll() is not None:
                raise Failure("后台启动失败，可用 stt serve --foreground 查看启动错误")
            time.sleep(0.05)
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        raise Failure("后台启动超时", 4)


def add_rules(sub):
    sub.add_argument("--rules", nargs="?", const="all", metavar="NAMES",
                     help="最后套用规则层：不带值时按配置全部执行，也可以写逗号分隔的组名 english、replace、numbers、format（stt rules --list 查看）")
    sub.add_argument("--rules-config", metavar="PATH", help="换一份规则预设（YAML），默认用构建时的 rules.yaml")


def hotwords(args):
    """--hotword 和 --hotword-file 合并去重；规则层的英文词表也用这份"""
    words = list(args.hotword)
    if getattr(args, "hotword_file", None):
        path = args.hotword_file.expanduser()
        if not path.is_file():
            raise Failure(f"热词文件不存在：{path}", 2)
        words += [line.strip() for line in path.read_text().splitlines() if line.strip() and not line.lstrip().startswith("#")]
    words = list(dict.fromkeys(w.strip() for w in words if w.strip()))
    from ai_voice.web.bias import LIMIT
    if len(words) > LIMIT:
        raise Failure(f"热词最多 {LIMIT} 个，现在 {len(words)} 个", 2)
    return words


def read_text(value):
    text = value if value is not None else sys.stdin.read()
    if not text.strip():
        raise Failure("没有要处理的文字", 2)
    return text


def add_rules_payload(args, payload, words):
    if args.rules is not None:
        path = args.rules_config and str(Path(args.rules_config).expanduser().resolve())
        payload.update(rules=args.rules, rules_config=path, hotwords=words)


def version():
    try:
        return config().get("version", "0.1.0")
    except ImportError:
        return "（未构建）"


def parser():
    cli = argparse.ArgumentParser(prog="stt", description="本机语音转文字，默认 Qwen；依赖和模型需自行准备")
    cli.add_argument("--version", action="version", version=f"stt {version()}")
    commands = cli.add_subparsers(dest="command")
    for name, help_text in [("transcribe", "转写音频文件"), ("warmup", "加载模型并预热；默认识别和整理一起")]:
        sub = commands.add_parser(name, help=help_text, description=help_text)
        if name == "transcribe":
            sub.add_argument("audio", type=Path, help="WAV / MP3 等 FFmpeg 支持的音频")
            sub.add_argument("--hotword", action="append", default=[],
                             help="热词，可重复指定。Qwen 在解码时给它们加分，不占提示词，几千个也不变慢；Nano 拼进提示词，建议几十个；sherpa 不支持")
            sub.add_argument("--hotword-file", type=Path, metavar="PATH", help="热词文件，一行一个，# 开头的行忽略；和 --hotword 合并")
            sub.add_argument("--raw", action="store_true", help="保留原始字形，默认输出简体")
            sub.add_argument("--system-prompt", metavar="TEXT", help="系统提示词，最多 6000 字符；仅 qwen 支持，其他模型报错")
            sub.add_argument("--context-stdin", action="store_true", help="从 stdin 读取上下文 JSON（v1）；仅 qwen 支持，其他模型报错；数据无效时回退")
            sub.add_argument("--tidy", action="store_true", help="识别后用本地 4B 整理口语（去口头禅、收改口、排列表），多占约 3.5 GB 内存；"
                                                                 "同时传了 --context-stdin 时，整理前先借屏幕纠正听错的词")
            sub.add_argument("--from", dest="start", type=float, metavar="SECONDS",
                             help="边录边转：从第几秒接着看（上次返回的 done_until，第一次传 0），只识别已经说完的段；仅 WAV")
            sub.add_argument("--final", action="store_true", help="边录边转的最后一次：录音已结束，剩下的全部识别；要和 --from 一起用")
            sub.add_argument("--verbose", action="store_true", help="采集额外的性能诊断，配合 --json 查看")
            add_rules(sub)
        else:
            sub.add_argument("--idle-timeout", type=int, metavar="SECONDS",
                             help="闲多少秒自动释放：正整数或 -1（不自动释放）；带 --only 时只设那一个，否则两个一起设；省略沿用当前设置，新后台默认 900")
            sub.add_argument("--only", choices=GROUPS, help="只预热一个：asr 识别，tidy 整理")
            sub.add_argument("--tidy", action="store_true", default=None, help="点名要整理模型：识别和整理一起预热，没装整理模型时报错而不是跳过")
        sub.add_argument("--tidy-model", choices=["lora", "base"], default="lora", help="整理模型：lora（默认，4B 加 LoRA）或 base（不带 LoRA）")
        sub.add_argument("--model", choices=["qwen", "nano", "sherpa"], default="qwen" if name == "transcribe" else None,
                         help="识别模型，默认 qwen" + ("" if name == "transcribe" else "；写了它又没写 --tidy 时，只预热识别"))
        sub.add_argument("--json", action="store_true", help="输出 JSON，包含分项耗时")
    serve = commands.add_parser("serve", help="启动后台并开放本机 HTTP，不预热；默认后台运行，已在运行就直接返回", description="启动后台并开放本机 HTTP，不预热")
    serve.add_argument("--foreground", action="store_true", help="留在前台，给 launchd、Docker、调试用；后台已在运行时报错")
    serve.add_argument("--port", type=int, metavar="PORT", help=f"HTTP 端口，只听 127.0.0.1，默认 {PORT}")
    serve.add_argument("--idle-timeout", type=int, metavar="SECONDS", help="新启动后台的空闲保留秒数：正整数或 -1，默认 -1（不自动退出）")
    serve.add_argument("--json", action="store_true", help="输出 JSON")
    tidy = commands.add_parser("tidy", help="整理一段文字（不识别）", description="用本地 4B 整理一段文字；省略 TEXT 时从 stdin 读取")
    tidy.add_argument("text", nargs="?", metavar="TEXT")
    tidy.add_argument("--tidy-model", choices=["lora", "base"], default="lora", help="整理模型：lora（默认）或 base")
    tidy.add_argument("--context-stdin", action="store_true", help="从 stdin 读取屏幕上下文 JSON（v1），整理前先借屏幕纠正听错的词；此时 TEXT 必须写在参数里")
    tidy.add_argument("--hotword", action="append", default=[], help="英文词表，规则层按它统一写法，可重复指定")
    tidy.add_argument("--verbose", action="store_true", help="采集额外的性能诊断，配合 --json 查看")
    add_rules(tidy)
    tidy.add_argument("--json", action="store_true", help="输出 JSON，包含分项耗时")
    rule = commands.add_parser("rules", help="只套用规则层（不启动后台）", description="对一段文字套用规则层；省略 TEXT 时从 stdin 读取")
    rule.add_argument("text", nargs="?", metavar="TEXT")
    rule.add_argument("--only", metavar="NAMES", default="all", help="只用这几组规则，逗号分隔；默认按配置全部执行")
    rule.add_argument("--rules-config", metavar="PATH", help="换一份规则预设（YAML），默认用构建时的 rules.yaml")
    rule.add_argument("--hotword", action="append", default=[], help="英文词表，按它统一写法，可重复指定")
    rule.add_argument("--list", action="store_true", help="列出规则组和组里的规则")
    rule.add_argument("--json", action="store_true", help="输出 JSON")
    release = commands.add_parser("release", help="释放模型、归还内存，后台不退出；忙时当前任务结束后释放",
                                  description="释放模型、归还内存，后台不退出；默认识别和整理都释放，下次用到时再加载")
    release.add_argument("--only", choices=GROUPS, help="只释放一个：asr 识别，tidy 整理")
    release.add_argument("--json", action="store_true", help="输出 JSON")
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
    helper.add_argument("topic", nargs="?", choices=["transcribe", "warmup", "serve", "tidy", "rules", "release", "status", "stop", "temp-dir",
                                                     "clean", "check", "info", "logs"])
    return cli


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "_daemon":
        from .server import main as serve
        serve(*map(int, sys.argv[2:4]))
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
        if args.command == "rules":
            from .postprocess import apply_rules, rule_names
            if args.list:
                print("\n".join(rule_names()))
                return
            text = read_text(args.text)
            output, info = apply_rules(text, list(dict.fromkeys(args.hotword)), args.only, args.rules_config)
            print(json.dumps(dict(text=output, text_input=text, rules=info), ensure_ascii=False, indent=2) if args.json else output)
            return
        if args.command == "serve":
            if args.port is not None and not 1 <= args.port <= 65535:
                cli.error("--port 必须在 1～65535 之间")
            idle = -1 if args.idle_timeout is None else args.idle_timeout
            if idle != -1 and idle <= 0:
                cli.error("--idle-timeout 必须是正整数或 -1")
            if args.foreground:
                from .server import main as run
                os.chdir(initialize()[1])
                run(args.port or PORT, idle)
                return
            ensure_server(args.port, idle)
            state = probe()
            http = state["http"]
            if args.port is not None and http["port"] != args.port:
                raise Failure(f"后台已在运行，HTTP 端口是 {http['port']}；要换端口先 stt stop", 2)
            if http["error"]:
                raise Failure(f"后台已启动，CLI 可用，但 HTTP 端口 {http['port']} 打不开：{http['error']}")
            print(json.dumps(dict(ok=True, url=http["url"], pid=state["pid"]), ensure_ascii=False, indent=2) if args.json else f"后台已就绪 · {http['url']}")
            return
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
        if args.command == "release":
            if probe():
                result = request(dict(action="release", **({"only": args.only} if args.only else {})), timeout=10)
            else:
                result = dict(accepted=True, deferred=False, released=[], models=[], message="后台未运行")
            print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else result["message"])
            return
        if args.command == "tidy":
            if args.context_stdin and args.text is None:
                raise Failure("--context-stdin 占用了 stdin，要整理的文字请写在参数里", 2)
            payload = dict(action="tidy", text=read_text(args.text), tidy_model=args.tidy_model)
            if args.verbose:
                payload["verbose"] = True
            add_rules_payload(args, payload, list(dict.fromkeys(args.hotword)))
            if args.context_stdin:
                from .prompts import read_context
                payload["context"] = read_context(sys.stdin.buffer)[0]
            ensure_server()
            result = request(payload)
            result["total_seconds"] = time.perf_counter() - started
            print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else result["text"])
            return
        payload = dict(action=args.command, model=args.model or "qwen")
        if args.command == "warmup":
            payload.update(warmup_choice(args.only, args.tidy, args.model), tidy_model=args.tidy_model)
        elif args.tidy:
            payload.update(tidy=True, tidy_model=args.tidy_model)
        if args.command == "warmup" and args.idle_timeout is not None:
            if args.idle_timeout != -1 and args.idle_timeout <= 0:
                cli.error("--idle-timeout 必须是正整数或 -1")
            payload["idle_timeout_seconds"] = args.idle_timeout
        if args.command == "transcribe":
            audio = args.audio.expanduser().resolve()
            if not audio.is_file():
                raise Failure(f"音频文件不存在：{audio}")
            words = hotwords(args)
            if args.model == "sherpa" and words:
                raise Failure("sherpa 不支持热词")
            payload.update(audio=str(audio), hotwords=words, raw=args.raw)
            if args.verbose:
                payload["verbose"] = True
            add_rules_payload(args, payload, words)
            stream = stream_options(args.start, args.final)
            if stream:
                if audio.suffix.lower() != ".wav":
                    raise Failure("--from 只支持 WAV", 2)
                payload["stream"] = stream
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
            skipped = result.get("tidy", {}).get("skipped")
            ready = [payload["model"]] * (args.only != "tidy") + ["整理模型"] * ("tidy" in result and not skipped)
            print(f"{' 和'.join(ready)} 已就绪 · 本次 {result['total_seconds']:.2f} 秒" + (f"；整理模型跳过：{result['tidy']['reason']}" if skipped else ""))
    except (Failure, OSError, ValueError) as error:
        details = getattr(error, "details", {})
        wait = details.get("retry_after_seconds")
        if getattr(args, "json", False) and args.command in ("transcribe", "tidy"):
            print(json.dumps(dict(error=str(error), code=getattr(error, "code", 1), **details), ensure_ascii=False), file=sys.stderr)
        else:
            suffix = f"，任务 {details['task_id']}" if "task_id" in details else ""
            print(f"stt: {error}" + suffix + (f"，预计约 {wait} 秒后空闲" if wait else ""), file=sys.stderr)
        sys.exit(getattr(error, "code", 1))
    except KeyboardInterrupt:
        print("stt: 已断开等待；后台任务会完成或超时", file=sys.stderr)
        sys.exit(130)
