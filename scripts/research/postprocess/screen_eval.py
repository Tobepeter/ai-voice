"""屏幕纠错评测：configs/postprocess/screen-cases.yaml 逐条跑，按类别统计；从项目根运行

用法：python scripts/research/postprocess/screen_eval.py [--adapter LoRA 目录] [--limit 屏幕字数]
默认挂 stt 用的 LoRA（纠错时临时关掉），和 stt 里的情况一致；输出 data/outputs/postprocess/screen.json（Git 不包含）
"""
import argparse
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import screen_fix
from materials import CONF, OUT
from pipeline import Cleaner

norm = lambda s: re.sub(r"[\s，。、？！,.?!：:；;]", "", s).lower()

ap = argparse.ArgumentParser()
ap.add_argument("--adapter", default="data/models/postprocess-lora/qwen3.5-4b-v2-step300")
ap.add_argument("--limit", type=int, default=screen_fix.SCREEN_LIMIT)
args = ap.parse_args()
screen_fix.SCREEN_LIMIT = args.limit

cleaner = Cleaner(adapter=args.adapter or None, prompt="lora")
fixer = screen_fix.ScreenFix(cleaner.model, cleaner.tokenizer, cleaner.sampler)
rows = []
for cat in yaml.safe_load((CONF / "screen-cases.yaml").read_text())["categories"]:
    for case in cat["cases"]:
        result = fixer.fix(case["screen"], case["input"])
        expect = case.get("expect", case["input"])
        ok = all(norm(w) in norm(result["text"]) for w in case["must"]) if case.get("must") else norm(result["text"]) == norm(expect)
        rows.append(dict(id=case["id"], category=cat["name"], fix=expect != case["input"], ok=ok, input=case["input"], expect=expect, **result))
    rs = [r for r in rows if r["category"] == cat["name"]]
    print(f"{cat['name']:6} {sum(r['ok'] for r in rs)}/{len(rs)}", flush=True)
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "screen.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
fix, keep = [r for r in rows if r["fix"]], [r for r in rows if not r["fix"]]
secs = sorted(r["seconds"] for r in rows)
print(f"该改的改对 {sum(r['ok'] for r in fix)}/{len(fix)}  不该改的没动 {sum(r['ok'] for r in keep)}/{len(keep)}"
      f"  校验退回 {sum(r['rejected'] for r in rows)} 处  每条中位 {secs[len(secs) // 2]:.2f}s  P90 {secs[int(len(secs) * .9)]:.2f}s")
