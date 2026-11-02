"""汇总各模型结果：规则计分、速度与内存；从项目根运行

规则检查只是初筛，最终结论以人工复核为准
输出：data/outputs/.../review.md（逐条对照，本机）与 data/reports/postprocess-evidence/ 下的汇总（可提交）
"""
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from materials import EVIDENCE, OUT, load_cases, load_models
from scoring import check

cases = {c["id"]: c for c in load_cases()}
def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


summary, review = [], ["# 逐条对照（规则初筛）\n"]
VARIANTS = [(m["name"], m["repo"], m["revision"], m["size_gb"], prompt)
            for prompt in ("zero", "fewshot") for m in load_models()]
for name, repo, rev, size, prompt in VARIANTS:
    path = OUT / (f"{name}.json" if prompt == "zero" else f"{name}--{prompt}.json")
    if not path.exists():
        continue
    data = json.loads(path.read_text())
    rows = [r for r in data["results"] if r["run"] == 0]
    by_cat, fails_all = {}, {}
    for r in rows:
        fails = check(cases[r["id"]], r["output"])
        fails_all[r["id"]] = fails
        cat = cases[r["id"]]["category"]
        by_cat.setdefault(cat, [0, 0])
        by_cat[cat][0] += not fails
        by_cat[cat][1] += 1
    timing = data["results"]
    summary.append(dict(
        name=name, prompt=prompt, repo=repo, hf_revision=rev, repo_gb=size, load_seconds=data["load_seconds"],
        passed=sum(not f for f in fails_all.values()), total=len(rows),
        by_category={k: f"{v[0]}/{v[1]}" for k, v in by_cat.items()},
        total_seconds_median=round(statistics.median(r["total_seconds"] for r in timing), 3),
        total_seconds_p90=round(pct([r["total_seconds"] for r in timing], 0.9), 3),
        ttft_seconds_median=round(statistics.median(r["ttft_seconds"] for r in timing), 3),
        generation_tps_median=round(statistics.median(r["generation_tps"] for r in timing), 1),
        prompt_tokens_median=statistics.median(r["prompt_tokens"] for r in timing),
        peak_memory_gb=max(r["peak_memory_gb"] for r in timing),
        truncated=sum(r["finish_reason"] != "stop" for r in timing),
        failed_ids={k: v for k, v in fails_all.items() if v},
    ))
    review.append(f"\n## {name} · {prompt}\n")
    for r in rows:
        mark = "✓" if not fails_all[r["id"]] else "✗ " + "；".join(fails_all[r["id"]])
        review.append(f"- **{r['id']}** {mark}\n  - 原文：{cases[r['id']]['input']}\n  - 输出：{r['output'].replace(chr(10), ' ⏎ ')}")

EVIDENCE.mkdir(parents=True, exist_ok=True)
(EVIDENCE / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
prefix = [json.loads(p.read_text())["summary"] for p in sorted(OUT.glob("*--prefix-cache.json"))]
(EVIDENCE / "prefix-cache.json").write_text(json.dumps(prefix, indent=2, ensure_ascii=False))
long = []
for path in sorted(OUT.glob("long-*.json")):
    data = json.loads(path.read_text())
    for r in data["results"]:
        for mode, run in r["runs"].items():
            long.append(dict(name=data["model"]["name"], id=r["id"], chars=r["chars"], chunks=len(r["chunks"]), mode=mode,
                             fails=run["fails"], ratio=run["ratio"], paragraphs=run["paragraphs"],
                             retried=sum(run.get("retried", [])), total_seconds=run["total"], tail_seconds=run["tail_seconds"]))
(EVIDENCE / "long.json").write_text(json.dumps(long, indent=2, ensure_ascii=False))
for special, title in (("verbose", "啰嗦口语专项"), ("request", "输入像请求专项")):
    special_cases = {c["id"]: c for c in load_cases(special)}
    rows_out = []
    for m in load_models():
        path = OUT / f"{m['name']}--fewshot--{special}.json"
        if not path.exists():
            continue
        rows = [r for r in json.loads(path.read_text())["results"] if r["run"] == 0]
        fails_all = {r["id"]: check(special_cases[r["id"]], r["output"]) for r in rows}
        by_cat = {}
        for r in rows:
            cat = special_cases[r["id"]]["category"]
            by_cat.setdefault(cat, [0, 0])
            by_cat[cat][0] += not fails_all[r["id"]]
            by_cat[cat][1] += 1
        rows_out.append(dict(name=m["name"], passed=sum(not f for f in fails_all.values()), total=len(rows),
                             by_category={k: f"{v[0]}/{v[1]}" for k, v in by_cat.items()},
                             failed_ids={k: v for k, v in fails_all.items() if v}))
        review.append(f"\n## {m['name']} · {title}\n")
        for r in rows:
            mark = "✓" if not fails_all[r["id"]] else "✗ " + "；".join(fails_all[r["id"]])
            review.append(f"- **{r['id']}** {mark}\n  - 原文：{special_cases[r['id']]['input']}\n  - 输出：{r['output'].replace(chr(10), ' ⏎ ')}")
    (EVIDENCE / f"{special}.json").write_text(json.dumps(rows_out, indent=2, ensure_ascii=False))
(OUT / "review.md").write_text("\n".join(review) + "\n")

cats = ["repair", "not_repair", "list", "narrative", "protect", "filler", "clean"]
print("| 模型 | 提示 | 通过 | " + " | ".join(cats) + " | 单句中位 | P90 | 首 token | 生成 tok/s | 峰值内存 GB | 加载 s |")
print("|---" * (len(cats) + 9) + "|")
for s in summary:
    print(f"| {s['name']} | {s['prompt']} | {s['passed']}/{s['total']} | " + " | ".join(s["by_category"].get(c, "-") for c in cats)
          + f" | {s['total_seconds_median']} | {s['total_seconds_p90']} | {s['ttft_seconds_median']} | {s['generation_tps_median']} | {s['peak_memory_gb']} | {s['load_seconds']} |")
