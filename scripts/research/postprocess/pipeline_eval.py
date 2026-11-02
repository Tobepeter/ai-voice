"""短句走完整整理流程（和调试台、实际使用相同）的评测；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/pipeline_eval.py [qwen3.5-4b-4bit]
bench.py 直接把短句交给模型；这里先切块、按规则提示列表、不符追问、兜底，再用同样的规则初筛
完整输出写入 data/outputs/postprocess/pipeline-<name>.json，汇总写入 data/reports/postprocess-evidence/pipeline.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from materials import EVIDENCE, OUT, load_cases
from pipeline import Cleaner
from scoring import check

name = sys.argv[1] if len(sys.argv) > 1 else "qwen3.5-4b-4bit"
cleaner = Cleaner(name)
outputs, summary = {}, []
for cases in ("cases", "verbose", "request"):
    rows = []
    for case in load_cases(cases):
        r = cleaner.clean(case["input"])
        rows.append(dict(id=case["id"], category=case["category"], output=r["output"], fails=check(case, r["output"]),
                         list_flags=[c["list"] for c in r["chunks"]], retried=r["retried"], fallback=r["fallback"],
                         seconds=r["total"]))
    by_cat = {}
    for row in rows:
        by_cat.setdefault(row["category"], [0, 0])
        by_cat[row["category"]][0] += not row["fails"]
        by_cat[row["category"]][1] += 1
    outputs[cases] = rows
    summary.append(dict(name=name, cases=cases, passed=sum(not r["fails"] for r in rows), total=len(rows),
                        by_category={k: f"{v[0]}/{v[1]}" for k, v in by_cat.items()},
                        failed_ids={r["id"]: r["fails"] for r in rows if r["fails"]},
                        fallback_ids=[r["id"] for r in rows if any(r["fallback"])]))
    print(cases, f"{summary[-1]['passed']}/{len(rows)}", summary[-1]["failed_ids"], flush=True)
(OUT / f"pipeline-{name}.json").write_text(json.dumps(outputs, indent=2, ensure_ascii=False))
(EVIDENCE / "pipeline.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
