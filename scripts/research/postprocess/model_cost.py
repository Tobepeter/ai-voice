"""原版模型的内存和速度；从项目根运行，一次一个模型，机器上别同时跑别的模型

用法：.venv/bin/python scripts/research/postprocess/model_cost.py qwen3.5-4b-4bit
走在用的完整流程（示范 + 前缀缓存），短句、中等、长段各若干条，跑两遍取每条较快的一次
"""
import json
import os
import resource
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import mlx.core as mx
from mlx.utils import tree_flatten
from materials import load_cases, load_long
from pipeline import Cleaner

GIB = 1024**3
name = sys.argv[1]
started = time.perf_counter()
cleaner = Cleaner(name)
load = time.perf_counter() - started
sizes = [p.stat().st_size for p in Path(cleaner.row["path"]).glob("*.safetensors")]
caches = sum(a.nbytes for _, cache in cleaner.prefixes.values() for c in cache for _, a in tree_flatten(c.state) if isinstance(a, mx.array))
texts = dict(short=[c["input"] for c in load_cases("cases")][:24], verbose=[c["input"] for c in load_cases("verbose")][:16])
tok = lambda t: len(cleaner.tokenizer.encode(t, add_special_tokens=False))
out = dict(model=name, load_seconds=round(load, 2), weights_gb=round(sum(sizes) / 1e9, 2), active_gib=round(mx.get_active_memory() / GIB, 2), prefix_cache_mib=round(caches / 1024**2))
mx.reset_peak_memory()
for key, items in texts.items():
    best = [min(cleaner.clean(t)["total"] for _ in range(2)) for t in items]
    out[key] = dict(median=round(statistics.median(best), 3), p90=round(sorted(best)[int(len(best) * .9)], 3))
long, count = [], 0
for case in load_long()[:3]:
    r = cleaner.clean(case["input"])
    long.append(r["total"])
    count += sum(tok(o) for o in r["chunk_outputs"])
chars = sum(len(c["input"]) for c in load_long()[:3])
out["long"] = dict(seconds=round(sum(long), 2), chars_per_second=round(chars / sum(long)), tokens_per_second=round(count / sum(long)))
out["tokens_per_100_chars"] = round(100 * sum(tok(c["input"]) for c in load_long()) / sum(len(c["input"]) for c in load_long()), 1)
out["peak_gib"] = round(mx.get_peak_memory() / GIB, 2)
out["rss_gib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / GIB, 2)
out["load_average"] = round(os.getloadavg()[0], 1)
print(json.dumps(out, ensure_ascii=False))
