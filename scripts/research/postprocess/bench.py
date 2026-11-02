"""单模型跑全部语料，记录加载、首 token、总耗时、生成速度与峰值内存；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/bench.py qwen3.5-2b-4bit [--runs 2] [--prompt fewshot] [--cases verbose]
贪心解码，关闭思考；第一次调用只做预热，不计入结果
--prompt zero 只用系统提示词；fewshot 额外放入 configs/postprocess/fewshot.yaml 的示范对话
--cases 默认跑 cases.yaml；verbose 跑啰嗦口语专项，request 跑输入像请求专项，结果文件名多一个对应后缀
"""
import argparse
import json
import platform
import re
import sys
import time
from pathlib import Path

import mlx.core as mx
import mlx_lm
from mlx_lm import load, stream_generate
from mlx_lm.sample_utils import make_sampler

sys.path.insert(0, str(Path(__file__).parent))
from materials import OUT, load_cases, load_shots, load_system_prompt

THINK = re.compile(r"<think>.*?</think>", re.S)

ap = argparse.ArgumentParser()
ap.add_argument("model")
ap.add_argument("--runs", type=int, default=1)
ap.add_argument("--max-tokens", type=int, default=256)
ap.add_argument("--prompt", choices=["zero", "fewshot"], default="zero")
ap.add_argument("--cases", choices=["cases", "verbose", "request"], default="cases")
args = ap.parse_args()

row = {r["name"]: r for r in json.loads((OUT / "models.json").read_text())}[args.model]
system = load_system_prompt()
shots = load_shots() if args.prompt == "fewshot" else []
cases = load_cases(args.cases)
sampler = make_sampler(temp=0.0)

start = time.perf_counter()
model, tokenizer = load(row["path"])
load_seconds = time.perf_counter() - start


def render(text):
    messages = [{"role": "system", "content": system}]
    for shot in shots:
        messages += [{"role": "user", "content": shot["input"]}, {"role": "assistant", "content": shot["output"]}]
    messages.append({"role": "user", "content": text})
    return tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False, enable_thinking=False)


def run(text):
    prompt = render(text)
    mx.reset_peak_memory()
    pieces, first, last = [], None, None
    t0 = time.perf_counter()
    for resp in stream_generate(model, tokenizer, prompt, max_tokens=args.max_tokens, sampler=sampler):
        if first is None:
            first = time.perf_counter() - t0
        pieces.append(resp.text)
        last = resp
    total = time.perf_counter() - t0
    raw = "".join(pieces)
    return dict(
        raw=raw, output=THINK.sub("", raw).strip(), ttft_seconds=round(first, 4), total_seconds=round(total, 4),
        prompt_tokens=last.prompt_tokens, prompt_tps=round(last.prompt_tps, 1),
        generation_tokens=last.generation_tokens, generation_tps=round(last.generation_tps, 1),
        peak_memory_gb=round(last.peak_memory, 3), finish_reason=last.finish_reason,
    )


run(cases[0]["input"])
results = []
for r in range(args.runs):
    for case in cases:
        results.append(dict(id=case["id"], run=r, **run(case["input"])))
        print(args.model, args.prompt, r, case["id"], results[-1]["total_seconds"], results[-1]["output"].replace("\n", " / "), flush=True)

suffix = ("" if args.prompt == "zero" else f"--{args.prompt}") + ("" if args.cases == "cases" else f"--{args.cases}")
(OUT / f"{args.model}{suffix}.json").write_text(json.dumps(dict(
    model=row, prompt=args.prompt, load_seconds=round(load_seconds, 3), runs=args.runs, max_tokens=args.max_tokens,
    sample_prompt=render(cases[0]["input"]), mlx=mx.__version__, mlx_lm=mlx_lm.__version__,
    machine=platform.platform(), results=results,
), indent=2, ensure_ascii=False))
