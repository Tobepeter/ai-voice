"""示范对话提示下，对比完整预填充与复用固定前缀 KV 缓存的输出和耗时；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/prefix_cache.py qwen3.5-4b-4bit
同一进程内逐条交替运行两种方式，减少机器负载波动带来的偏差
固定前缀取两个不同输入渲染结果的最长公共 token 前缀，保证切分点与完整模板一致
Qwen3.5 含线性注意力层，缓存不能回退，所以只预填充前缀、不生成，每次请求深拷贝一份
"""
import copy
import json
import statistics
import sys
import time
from pathlib import Path

import mlx.core as mx
from mlx_lm import load, stream_generate
from mlx_lm.models.cache import make_prompt_cache
from mlx_lm.sample_utils import make_sampler

sys.path.insert(0, str(Path(__file__).parent))
from materials import OUT, load_cases, load_shots, load_system_prompt

name = sys.argv[1]
row = {r["name"]: r for r in json.loads((OUT / "models.json").read_text())}[name]
system = load_system_prompt()
shots = load_shots()
cases = load_cases()
sampler = make_sampler(temp=0.0)

model, tokenizer = load(row["path"])
base = [{"role": "system", "content": system}]
for shot in shots:
    base += [{"role": "user", "content": shot["input"]}, {"role": "assistant", "content": shot["output"]}]


def encode(text):
    prompt = tokenizer.apply_chat_template(base + [{"role": "user", "content": text}], add_generation_prompt=True,
                                           tokenize=False, enable_thinking=False)
    return tokenizer.encode(prompt, add_special_tokens=False)


a, b = encode("甲"), encode("乙乙")
n = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
prefix = a[:n]

start = time.perf_counter()
cache = make_prompt_cache(model)
model(mx.array([prefix]), cache=cache)
mx.eval([c.state for c in cache])
build_seconds = time.perf_counter() - start


def gen(tokens, prompt_cache=None):
    pieces, first = [], None
    t0 = time.perf_counter()
    for resp in stream_generate(model, tokenizer, mx.array(tokens), max_tokens=256, sampler=sampler,
                                prompt_cache=prompt_cache):
        first = first or time.perf_counter() - t0
        pieces.append(resp.text)
    return "".join(pieces).strip(), round(first, 4), round(time.perf_counter() - t0, 4)


gen(encode(cases[0]["input"]))
results = []
for case in cases:
    ids = encode(case["input"])
    assert ids[:n] == prefix
    full_out, full_ttft, full_total = gen(ids)
    cached_out, cached_ttft, cached_total = gen(ids[n:], copy.deepcopy(cache))
    results.append(dict(id=case["id"], same=full_out == cached_out, full_output=full_out, cached_output=cached_out,
                        full_ttft=full_ttft, full_total=full_total, cached_ttft=cached_ttft, cached_total=cached_total))

med = lambda k: round(statistics.median(r[k] for r in results), 3)
summary = dict(name=name, prefix_tokens=n, build_seconds=round(build_seconds, 3),
               same=sum(r["same"] for r in results), total=len(results),
               full_ttft_median=med("full_ttft"), full_total_median=med("full_total"),
               cached_ttft_median=med("cached_ttft"), cached_total_median=med("cached_total"),
               diffs={r["id"]: [r["full_output"], r["cached_output"]] for r in results if not r["same"]})
(OUT / f"{name}--prefix-cache.json").write_text(json.dumps(dict(summary=summary, results=results), indent=2, ensure_ascii=False))
print(json.dumps(summary, ensure_ascii=False))
