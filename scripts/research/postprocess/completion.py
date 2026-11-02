"""基础模型（Base）用续写格式整理：短句全部用例，加长文整段 / 切块；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/completion.py qwen3.5-4b-base-4bit [--cases verbose] [--skip-long]
基础模型没有经过指令微调，不用聊天模板：开头写整理规则（取自 prompt.txt），接着是 fewshot.yaml 的示范，
格式为「原文：… / 整理：…」，最后接要整理的原文和「整理：」，让模型往下续写。示范之间用空行分隔，所以续写遇到空行就停
复用规则 + 示范的前缀缓存；长文切块和分段规则与 longform.py 相同，块之间不传上下文
短句结果按 bench.py 的结构写成 <name>--fewshot.json（专项物料再加 --verbose 后缀），长文按 longform.py 的结构写成 long-<name>.json，report.py、view_long.py 直接汇总
"""
import argparse
import copy
import json
import platform
import re
import sys
import time
from pathlib import Path

import mlx.core as mx
import mlx_lm
from mlx_lm import load, stream_generate
from mlx_lm.models.cache import make_prompt_cache
from mlx_lm.sample_utils import make_sampler
from opencc import OpenCC

sys.path.insert(0, str(Path(__file__).parent))
from chunking import paragraph, split
from materials import CONF, OUT, load_cases, load_long, load_shots
from scoring import check_long

ap = argparse.ArgumentParser()
ap.add_argument("model")
ap.add_argument("--cases", choices=["cases", "verbose", "request"], default="cases")
ap.add_argument("--skip-long", action="store_true")
args = ap.parse_args()
name = args.model
row = {r["name"]: r for r in json.loads((OUT / "models.json").read_text())}[name]
sampler = make_sampler(temp=0.0)
t2s = OpenCC("t2s").convert
start = time.perf_counter()
model, tokenizer = load(row["path"])
load_seconds = round(time.perf_counter() - start, 3)

rules = [line for line in (CONF / "prompt.txt").read_text().splitlines() if re.match(r"\d+\.", line)]
head = "以下是语音输入的转写原文，以及按规则整理后的文字。\n整理规则：\n" + "\n".join(rules) + "\n\n"
head += "".join(f"原文：{s['input']}\n整理：{s['output']}\n\n" for s in load_shots())


def render(text):
    return f"{head}原文：{text}\n整理："


def encode(text):
    return tokenizer.encode(render(text), add_special_tokens=False)


a, b = encode("甲"), encode("乙乙")
n_prefix = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
prefix_cache = make_prompt_cache(model)
model(mx.array([a[:n_prefix]]), cache=prefix_cache)
mx.eval([c.state for c in prefix_cache])


def generate(text):
    ids = encode(text)
    assert ids[:n_prefix] == a[:n_prefix]
    mx.reset_peak_memory()
    out, first, last, reason = "", None, None, None
    t0 = time.perf_counter()
    for resp in stream_generate(model, tokenizer, mx.array(ids[n_prefix:]), max_tokens=3 * len(text) + 64, sampler=sampler,
                                prompt_cache=copy.deepcopy(prefix_cache)):
        first = first or time.perf_counter() - t0
        out += resp.text
        last, reason = resp, resp.finish_reason
        if "\n\n" in out or "\n原文：" in out:
            reason = "stop"
            break
    out = re.split(r"\n\n|\n原文：", out)[0].strip()
    return dict(output=t2s(out), ttft_seconds=round(first, 4), total_seconds=round(time.perf_counter() - t0, 4),
                prompt_tokens=last.prompt_tokens, prompt_tps=round(last.prompt_tps, 1),
                generation_tokens=last.generation_tokens, generation_tps=round(last.generation_tps, 1),
                peak_memory_gb=round(last.peak_memory, 3), finish_reason=reason)


generate("嗯，那个，我们明天再聊吧")
results = []
cases = load_cases(args.cases)
for case in cases:
    results.append(dict(id=case["id"], run=0, **generate(case["input"])))
    print(name, case["id"], results[-1]["total_seconds"], results[-1]["output"].replace("\n", " / "), flush=True)
suffix = "--fewshot" + ("" if args.cases == "cases" else f"--{args.cases}")
(OUT / f"{name}{suffix}.json").write_text(json.dumps(dict(
    model=row, prompt="fewshot", format="completion", load_seconds=load_seconds, runs=1, prefix_tokens=n_prefix,
    sample_prompt=render(cases[0]["input"]), mlx=mx.__version__, mlx_lm=mlx_lm.__version__,
    machine=platform.platform(), results=results,
), indent=2, ensure_ascii=False))

if args.skip_long:
    sys.exit()
long = []
for case in load_long():
    src = case["input"]
    chunks = split(src)
    whole = generate(src)
    runs = {"whole": dict(output=whole["output"], total=whole["total_seconds"], chunk_seconds=[whole["total_seconds"]])}
    outs = [generate(c["text"]) for c in chunks]
    texts = [re.sub(r"\n\s*\n", "\n", o["output"]) for o in outs]
    times = [o["total_seconds"] for o in outs]
    runs["chunk"] = dict(output=paragraph(chunks, texts), chunk_outputs=texts, chunk_seconds=times,
                         retried=[False] * len(chunks), total=round(sum(times), 3))
    for mode, r in runs.items():
        r["fails"], r["ratio"], r["paragraphs"] = check_long(case, src, r["output"])
        r["tail_seconds"] = r["chunk_seconds"][-1]
        print(name, case["id"], mode, f"total={r['total']}s tail={r['tail_seconds']}s ratio={r['ratio']} paras={r['paragraphs']}",
              r["fails"] or "OK", flush=True)
    long.append(dict(id=case["id"], chars=len(src), chunks=chunks, runs=runs))
(OUT / f"long-{name}.json").write_text(json.dumps(dict(model=row, format="completion", prefix_tokens=n_prefix, results=long),
                                                   indent=2, ensure_ascii=False))
