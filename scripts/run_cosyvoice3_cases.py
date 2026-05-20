#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "voice-cloning" / "cosyvoice3-cases.yaml"
PYTHON = ROOT / "external" / "CosyVoice" / ".venv" / "bin" / "python"
RUNNER = ROOT / "scripts" / "run_cosyvoice.py"
REPORT_ROOT = ROOT / "data" / "reports" / "voice-cloning" / "cosyvoice3"


def project_path(path_text: str) -> Path:
    path = Path(path_text).expanduser()
    if path.is_absolute():
        return path
    return ROOT / path


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def read_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def select_cases(config: dict, case_ids: list[str], groups: list[str], limit: int | None) -> list[dict]:
    cases = list(config["cases"])
    if case_ids:
        wanted = set(case_ids)
        cases = [case for case in cases if case["id"] in wanted]
    if groups:
        wanted_groups = set(groups)
        cases = [case for case in cases if case["group"] in wanted_groups]
    if limit is not None:
        cases = cases[:limit]
    return cases


def parse_runner_meta(stdout: str) -> dict | None:
    start = stdout.rfind("{")
    end = stdout.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(stdout[start : end + 1])
    except json.JSONDecodeError:
        return None


def build_command(config: dict, case: dict) -> list[str]:
    mode = case.get("mode", "zero-shot")
    command = [
        str(PYTHON),
        str(RUNNER),
        "--model-dir",
        case.get("model_dir", config["model_dir"]),
        "--mode",
        mode,
        "--prompt-wav",
        case.get("prompt_wav", config["default_prompt_wav"]),
        "--output",
        case["output"],
    ]

    if case.get("text_frontend") is False:
        command.append("--no-text-frontend")

    if case.get("stream") is True:
        command.append("--stream")

    if "speed" in case:
        command.extend(["--speed", str(case["speed"])])

    if "target_text" in case:
        command.extend(["--target-text", case["target_text"]])
    else:
        command.extend(["--tts-text", case["tts_text"]])

    if mode == "zero-shot":
        prompt_prefix = case.get("prompt_prefix", config.get("prompt_prefix", ""))
        if prompt_prefix:
            command.extend(["--prompt-prefix", prompt_prefix])
        if "prompt_text" in case:
            command.extend(["--prompt-text", case["prompt_text"]])
    elif mode == "instruct":
        if "instruction_file" in case:
            command.extend(["--instruction-file", case["instruction_file"]])
        else:
            command.extend(["--instruction", case["instruction"]])

    return command


def load_previous_results() -> list[dict]:
    path = REPORT_ROOT / "run-results.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("results", [])


def merge_results(previous: list[dict], current: list[dict]) -> list[dict]:
    merged: dict[str, dict] = {}
    order: list[str] = []
    for item in previous + current:
        case_id = item["case"]["id"]
        if case_id not in merged:
            order.append(case_id)
        merged[case_id] = item
    return [merged[case_id] for case_id in order]


def write_group_reports(results: list[dict]) -> None:
    REPORT_ROOT.mkdir(parents=True, exist_ok=True)
    groups: dict[str, list[dict]] = {}
    for result in results:
        groups.setdefault(result["case"]["group"], []).append(result)

    index_lines = [
        "# CosyVoice3 Reports",
        "",
        "## 说明",
        "",
        "这里记录 CosyVoice3 分组测试结果。音频和 JSON 是机器产物，Markdown 是手写观察入口。",
        "",
        "## 分组",
        "",
    ]
    for group in sorted(groups):
        index_lines.append(f"- [{group}.md](./{group}.md)")
    index_lines.extend(["", "## 原始运行记录", "", "- `run-results.json`"])
    (REPORT_ROOT / "README.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")

    for group, group_results in sorted(groups.items()):
        lines = [
            f"# CosyVoice3 {group}",
            "",
            "## Cases",
            "",
        ]
        for result in group_results:
            case = result["case"]
            meta = result.get("meta") or {}
            output = meta.get("output") or str(project_path(case["output"]))
            lines.extend(
                [
                    f"### {case['id']}",
                    "",
                    f"- status: `{result['status']}`",
                    f"- mode: `{case.get('mode', 'zero-shot')}`",
                    f"- output: [{Path(output).name}](../../../../{rel(Path(output))})",
                    f"- duration: `{meta.get('duration_sec', 'n/a')}s`",
                    f"- load: `{meta.get('load_sec', 'n/a')}s`",
                    f"- generate: `{meta.get('generate_sec', 'n/a')}s`",
                    f"- text: `{case.get('tts_text') or case.get('target_text')}`",
                    "",
                    "人工听感：待补",
                    "",
                ]
            )
            if result["status"] != "ok":
                lines.extend(["失败摘要：", "", "```text", result.get("stderr_tail", ""), "```", ""])
        (REPORT_ROOT / f"{group}.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run configured CosyVoice3 cases.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--group", action="append", default=[])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--stop-on-error", action="store_true")
    parser.add_argument("--merge-results", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--write-reports", action="store_true")
    args = parser.parse_args()

    config_path = project_path(args.config)
    config = read_config(config_path)
    cases = select_cases(config, args.case, args.group, args.limit)
    if not cases:
        raise SystemExit("No cases selected")

    results = []
    started_at = time.perf_counter()
    for index, case in enumerate(cases, start=1):
        command = build_command(config, case)
        print(f"[{index}/{len(cases)}] {case['id']} -> {case['output']}", flush=True)
        if args.dry_run:
            print(" ".join(command))
            continue

        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        meta = parse_runner_meta(result.stdout)
        item = {
            "case": case,
            "status": "ok" if result.returncode == 0 else "failed",
            "returncode": result.returncode,
            "meta": meta,
            "stdout_tail": result.stdout[-4000:],
            "stderr_tail": result.stderr[-4000:],
        }
        results.append(item)
        if result.returncode != 0:
            print(result.stderr[-1200:], file=sys.stderr)
            if args.stop_on_error:
                break

    if not args.dry_run:
        REPORT_ROOT.mkdir(parents=True, exist_ok=True)
        final_results = merge_results(load_previous_results(), results) if args.merge_results else results
        payload = {
            "config": rel(config_path),
            "elapsed_sec": round(time.perf_counter() - started_at, 3),
            "results": final_results,
        }
        (REPORT_ROOT / "run-results.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        if args.write_reports:
            write_group_reports(final_results)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
