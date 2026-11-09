"""Groq Whisper 跑 STT 固定集，和本机 Qwen 用同一套计分。从项目根运行：
PYTHONPATH=src:scripts .venv/bin/python scripts/research/stt/groq-fair.py
需要环境变量 GROQ_API_KEY，结果在 data/outputs/groq-fair/"""
import json
import os
import time
import urllib.error
import urllib.request
import uuid
from collections import defaultdict
from pathlib import Path

from fair_stt_report import score

OUT = Path("data/outputs/groq-fair")
MODELS = ["whisper-large-v3", "whisper-large-v3-turbo"]
LANGUAGE = dict(zh="zh", mixed="zh", en="en", silence="zh")
GAP = 3.2  # 免费档每分钟 20 次


def call(path, model, language):
    boundary = uuid.uuid4().hex
    fields = dict(model=model, language=language, response_format="json", temperature="0")
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()]
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{Path(path).name}"\r\nContent-Type: audio/wav\r\n\r\n'.encode() + Path(path).read_bytes() + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    headers = {"Authorization": "Bearer " + os.environ["GROQ_API_KEY"], "Content-Type": f"multipart/form-data; boundary={boundary}", "User-Agent": "ai-voice-eval/1"}
    for attempt in range(6):
        started = time.perf_counter()
        try:
            request = urllib.request.Request("https://api.groq.com/openai/v1/audio/transcriptions", b"".join(parts), headers)
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.load(response)["text"].strip(), time.perf_counter() - started, None
        except urllib.error.HTTPError as error:
            if error.code != 429 and error.code < 500:
                return "", 0, f"{error.code} {error.read()[:200].decode(errors='replace')}"
            time.sleep(min(90, float(error.headers.get("retry-after") or 20)))
        except OSError as error:
            time.sleep(5 + attempt * 5)
            last = repr(error)
    return "", 0, locals().get("last", "retries exhausted")


def run(cases, model):
    path = OUT / f"{model}.jsonl"
    done = {json.loads(x)["case_id"] for x in path.read_text().splitlines()} if path.exists() else set()
    with path.open("a") as out:
        for case in cases:
            if case["case_id"] in done:
                continue
            text, seconds, error = call(case["audio"], model, LANGUAGE[case["group"]])
            out.write(json.dumps(dict(case_id=case["case_id"], text=text, seconds=round(seconds, 3), error=error), ensure_ascii=False) + "\n")
            out.flush()
            time.sleep(GAP)


def summary(cases, excluded, rows):
    groups, short, fails, silence = defaultdict(lambda: [0, 0]), [], 0, []
    for case in cases:
        row = rows.get(case["case_id"])
        if row is None or row.get("error"):
            fails += 1
            continue
        if case["group"] == "silence":
            silence.append(row["text"])
            continue
        if case["case_id"] in excluded:
            continue
        errors, total = score(case["reference"], row["text"], case["group"])
        groups[case["group"]][0] += errors
        groups[case["group"]][1] += total
        got = score(row["text"], row["text"], case["group"])[1]
        if got < total * 0.7:
            short.append(case["case_id"])
    return dict(rate={k: round(a / b * 100, 2) for k, (a, b) in groups.items()}, short_output=short, failed=fails, silence=silence)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cases = json.loads(Path("data/input/fair-stt/manifest.json").read_text())["samples"]
    excluded = {x["case_id"] for x in json.loads(Path("data/input/fair-stt/quality-exclusions.json").read_text())}
    for model in MODELS:
        run(cases, model)
    result = {}
    for model in MODELS:
        result[model] = summary(cases, excluded, {r["case_id"]: r for r in map(json.loads, (OUT / f"{model}.jsonl").read_text().splitlines())})
    qwen = json.loads(Path("data/outputs/priority-stt/qwen.json").read_text())["rows"]
    result["qwen-local"] = summary(cases, excluded, {r["case_id"]: r for r in qwen if r["repeat"] == 0})
    (OUT / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=1))


main()
