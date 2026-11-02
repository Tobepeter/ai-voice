"""预筛 LoRA 候选：用现在的整理流程跑一遍，和答案比较后分堆；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/lora_screen.py [qwen3.5-4b-4bit]
比较时去掉空白和标点、统一成简体，只看文字；列表结构单独比较
- 已会：文字相似度 ≥ 0.95，列表结构一致
- 接近：相似度 0.85–0.95，多是措辞小差别
- 不会：其余；答案里还留着「从而从而」这类重复的另标「答案可疑」，人工看一眼，多半是数据本身没标好
自制的提问、指令类另看有没有答非所问：模型输出和原文的重合度低于兜底阈值就记为答非所问，归入不会
（这时最终结果是兜底退回的原文，看着和答案一样，但模型本身没做对）
原文和答案都和上次一样的候选直接沿用上次的结果，只跑新增或改动过的；加 --summary 只重算汇总，不跑模型
完整结果写入 data/outputs/postprocess/lora/screened.jsonl，汇总写入 data/reports/postprocess-evidence/lora-screen.json
"""
import difflib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from guard import THRESHOLD, coverage
from materials import EVIDENCE, OUT
from pipeline import Cleaner, t2s
from scoring import is_list

LORA = OUT / "lora"
PUNCT = re.compile(r"[\s，。！？、；：“”‘’（）()《》\-—…,.!?;:'\"0-9]+\.?")
REPEAT = re.compile(r"(.{2,})\1")


def norm(text):
    return PUNCT.sub("", t2s(text))


def similarity(a, b):
    return difflib.SequenceMatcher(None, norm(a), norm(b), autojunk=False).ratio()


def bucket(row):
    if row["answered"]:
        return "不会"
    same_shape = is_list(row["output"]) == is_list(row["target"])
    if row["similarity"] >= 0.95 and same_shape:
        return "已会"
    if row["similarity"] >= 0.85 and same_shape:
        return "接近"
    return "不会"


def summarize(rows, name):
    summary = {}
    for r in rows:
        key = f"{r['source']}/{r['category']}"
        s = summary.setdefault(key, Counter())
        s[r["bucket"]] += 1
        s["答案可疑"] += r["suspect_target"]
        s["答非所问"] += r["answered"]
        s["退回原文"] += r["fallback"]
    summary = {k: dict(v) for k, v in summary.items()}
    (EVIDENCE / "lora-screen.json").write_text(json.dumps(dict(model=name, total=len(rows), by_group=summary),
                                                          indent=2, ensure_ascii=False))
    for k, v in summary.items():
        print(k, v)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    name = args[0] if args else "qwen3.5-4b-4bit"
    if "--summary" in sys.argv:
        rows = [json.loads(line) for line in (LORA / "screened.jsonl").read_text().splitlines()]
        for r in rows:
            r["bucket"] = bucket(r)
            r["suspect_target"] = r["bucket"] == "不会" and bool(REPEAT.search(norm(r["target"])))
        with (LORA / "screened.jsonl").open("w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        return summarize(rows, name)
    rows = [json.loads(line) for line in (LORA / "candidates.jsonl").read_text().splitlines()]
    previous = {}
    if (LORA / "screened.jsonl").exists():
        for line in (LORA / "screened.jsonl").read_text().splitlines():
            r = json.loads(line)
            previous[r["input"], r["target"]] = r
    print("沿用上次结果", sum((r["input"], r["target"]) in previous for r in rows), "条，新跑",
          sum((r["input"], r["target"]) not in previous for r in rows), "条", flush=True)
    cleaner = Cleaner(name)
    out = []
    for i, row in enumerate(rows, 1):
        if (row["input"], row["target"]) in previous:
            old = previous[row["input"], row["target"]]
            out.append(dict(old, id=row["id"], source=row["source"], category=row["category"]))
            continue
        result = cleaner.clean(row["input"])
        row = dict(row, output=result["output"], seconds=result["total"], fallback=any(result["fallback"]))
        row["similarity"] = round(similarity(row["output"], row["target"]), 3)
        row["answered"] = row["category"] == "request" and coverage(row["input"], result["chunk_outputs"][0]) < THRESHOLD
        row["bucket"] = bucket(row)
        row["suspect_target"] = row["bucket"] == "不会" and bool(REPEAT.search(norm(row["target"])))
        out.append(row)
        if i % 200 == 0:
            print(i, "/", len(rows), dict(Counter(r["bucket"] for r in out)), flush=True)
    with (LORA / "screened.jsonl").open("w") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    summarize(out, name)


if __name__ == "__main__":
    main()
