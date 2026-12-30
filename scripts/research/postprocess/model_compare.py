"""不带 LoRA 的原版模型公平对比；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/model_compare.py qwen3.5-4b-4bit      每个模型跑一次，可同时跑
      .venv/bin/python scripts/research/postprocess/model_compare.py --report               汇总比较
题目：CS2W 公开测试集随机 300 句（真人口语 + 人工标注的书面答案，没有用来调过提示词），加自制的 82 条短物料
条件：full 是在用的完整流程（提示词和示范是对着 Qwen 调的）；neutral 只给一句中性提示，不带示范和规则
输出写入 data/outputs/postprocess/compare-<模型>.json
"""
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from materials import EVIDENCE, OUT, load_cases
from scoring import check

NEUTRAL = "把用户说的口语整理成通顺的书面文字：去掉口头禅、重复和说错后改口的部分，意思不变，不要回答内容，只输出整理后的文字。"
SETS = ("cases", "verbose", "request")


def public():
    rows = [json.loads(line) for line in Path("data/input/postprocess-lora/cs2w-test-test.jsonl").read_text().splitlines() if line.strip()]
    rows = [r for r in rows if len(r["content"]) >= 10]
    return sorted(random.Random(0).sample(rows, 300), key=lambda r: r["id"])


def run(name):
    from pipeline import PROMPTS, Cleaner, t2s
    PROMPTS["neutral"] = dict(system=lambda: NEUTRAL, list=None, prose=None)
    result = {}
    for mode in ("full", "neutral"):
        cleaner = Cleaner(name, shots=mode == "full", prompt=mode)
        go = (lambda text: cleaner.clean(text)["output"]) if mode == "full" else (lambda text: cleaner.whole(text)[0])
        result[mode] = {"cs2w": {r["id"]: go(r["content"]) for r in public()}}
        for key in SETS:
            result[mode][key] = {c["id"]: go(c["input"]) for c in load_cases(key)}
        print(name, mode, "完成", flush=True)
    (OUT / f"compare-{name}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))


plain = lambda text: re.sub(r"[\W_]", "", text).lower()


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


def report(names=("qwen3.5-4b-4bit", "spark-x2.6-4b-4bit")):
    data = {n: json.loads((OUT / f"compare-{n}.json").read_text()) for n in names}
    summary = {}
    for mode in ("full", "neutral"):
        errors, rows = {}, public()
        for n in names:
            out = data[n][mode]
            errors[n] = [distance(plain(r["ref"]), plain(out["cs2w"][str(r["id"])])) for r in rows]
            total = sum(len(plain(r["ref"])) for r in rows)
            own = {k: sum(not check(c, out[k][c["id"]]) for c in load_cases(k)) for k in SETS}
            summary[f"{n}/{mode}"] = dict(cs2w_error=round(100 * sum(errors[n]) / total, 2), cs2w_exact=sum(e == 0 for e in errors[n]), cs2w_total=len(rows), **own)
        a, b = (errors[n] for n in names)
        rng, diff = random.Random(1), []
        for _ in range(4000):
            pick = [rng.randrange(len(rows)) for _ in rows]
            diff.append(100 * sum(b[i] - a[i] for i in pick) / sum(len(plain(rows[i]["ref"])) for i in pick))
        diff.sort()
        summary[f"compare/{mode}"] = dict(first_better=sum(x < y for x, y in zip(a, b)), second_better=sum(x > y for x, y in zip(a, b)),
                                          same=sum(x == y for x, y in zip(a, b)), diff_ci95=[round(diff[100], 2), round(diff[-101], 2)])
    # 不改稿直接交原文的错误率，当参照
    summary["untouched"] = round(100 * sum(distance(plain(r["ref"]), plain(r["content"])) for r in rows) / total, 2)
    (EVIDENCE / "model-compare.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    for k, v in summary.items():
        print(k, v)


if __name__ == "__main__":
    report() if sys.argv[1] == "--report" else run(sys.argv[1])
