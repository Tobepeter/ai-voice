"""在 LoRA 验证集上评测某个配置；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/lora_eval.py [qwen3.5-4b-4bit] [--adapter 目录] [--no-shots]
验证集是 lora_build.py 留出的 15%，和训练集同分布（自制样本和训练集共用模板），结果偏乐观；最终以 configs/postprocess 的测试物料为准
分堆规则同 lora_screen.py；汇总按配置合并写入 data/reports/postprocess-evidence/lora-eval.json
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from guard import THRESHOLD, coverage
from lora_screen import LORA, bucket, similarity
from materials import EVIDENCE
from pipeline import from_args

cleaner, tag = from_args(sys.argv[1:])
rows = [json.loads(line) for line in (LORA / "data/valid.jsonl").read_text().splitlines()]
results = []
for s in rows:
    source, target = s["messages"][1]["content"], s["messages"][2]["content"]
    r = cleaner.clean(source)
    row = dict(s["meta"], input=source, target=target, output=r["output"])
    row["similarity"] = round(similarity(r["output"], target), 3)
    row["answered"] = row["category"] == "request" and coverage(source, r["chunk_outputs"][0]) < THRESHOLD
    row["bucket"] = bucket(row)
    row["before"] = s["meta"]["bucket"]
    results.append(row)
summary = {}
for r in results:
    s = summary.setdefault(f"{r['source']}/{r['category']}", Counter())
    s[r["bucket"]] += 1
    s["答非所问"] += r["answered"]
    s["原来不会、现在已会"] += r["before"] == "不会" and r["bucket"] == "已会"
    s["原来已会、现在不会"] += r["before"] == "已会" and r["bucket"] == "不会"
total = Counter(r["bucket"] for r in results)
print(tag, dict(total), "答非所问", sum(r["answered"] for r in results))
for k, v in sorted(summary.items()):
    print(" ", k, dict(v))
(LORA / f"eval-{tag}.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
path = EVIDENCE / "lora-eval.json"
merged = json.loads(path.read_text()) if path.exists() else {}
merged[tag] = dict(total=dict(total), answered=sum(r["answered"] for r in results),
                   by_group={k: dict(v) for k, v in summary.items()})
path.write_text(json.dumps(merged, indent=2, ensure_ascii=False))
