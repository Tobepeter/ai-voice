"""按预筛结果组 LoRA 训练集和验证集；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/lora_build.py
读取 lora_screen.py 的 data/outputs/postprocess/lora/screened.jsonl，选样规则：
- 不会的全取，去掉答案可疑的；接近的取一半；已会的取三成，用来锚住原有的好习惯
- 形似改口、形似口头禅这两类已会的取八成：第一版 LoRA 学了改口后把「他想吃苹果，她想吃香蕉」删成一半，要多给反例对冲
- CS2W 里标注为口语词改写的不要（会把模型训成书面腔）；只要切块后只有一块的，和实际逐块整理时的输入一致
每组再留 15% 做验证集。格式是 mlx-lm 的对话格式：短提示词 prompt-lora.txt（按切块规则加短版列举提示）+ 原文 → 答案，不放示范对话
（mlx-lm 训练 Qwen3.5 时线性注意力逐个 token 计算，长提示词会让内存爆掉，见 pipeline.py）
写入 data/outputs/postprocess/lora/data/{train,valid}.jsonl
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from chunking import split
from lora_data import INPUT, LORA, cfg
from pipeline import PROMPTS

TAKE = {"不会": 1.0, "接近": 0.5, "已会": 0.3}
ANCHOR = {"contrast": 0.8, "keep": 0.8}
VALID = 0.15


def colloquial():
    """CS2W 里标注了口语词改写的原文"""
    texts = set()
    for path in INPUT.glob("cs2w-*.jsonl"):
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row["colloquial_word_num"] > 0:
                texts.add(row["content"])
    return texts


def sample(row):
    chunks = split(row["input"])
    flag = chunks[0]["list"]
    prompt = PROMPTS["lora"]
    hint = {True: prompt["list"], False: prompt["prose"], None: None}[flag]
    system = prompt["system"]() + ("\n" + hint if hint else "")
    return {"messages": [{"role": "system", "content": system}, {"role": "user", "content": row["input"]},
                         {"role": "assistant", "content": row["target"]}], "meta": {k: row[k] for k in ("id", "source", "category", "bucket")}}


def main():
    rng = random.Random(cfg["seed"])
    rows = [json.loads(line) for line in (LORA / "screened.jsonl").read_text().splitlines()]
    skip = colloquial()
    groups = {}
    for r in rows:
        if r["suspect_target"] or (r["source"] == "cs2w" and r["input"] in skip) or len(split(r["input"])) != 1:
            continue
        groups.setdefault((r["source"], r["category"], r["bucket"]), []).append(r)
    train, valid = [], []
    for (source, category, bucket), items in sorted(groups.items()):
        rng.shuffle(items)
        take = ANCHOR.get(category, TAKE[bucket]) if bucket == "已会" else TAKE[bucket]
        items = items[:round(len(items) * take)]
        n_valid = round(len(items) * VALID)
        valid += [sample(r) for r in items[:n_valid]]
        train += [sample(r) for r in items[n_valid:]]
    rng.shuffle(train)
    out = LORA / "data"
    out.mkdir(parents=True, exist_ok=True)
    for name, data in (("train", train), ("valid", valid)):
        with (out / f"{name}.jsonl").open("w") as f:
            for s in data:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print("训练", len(train), "条，验证", len(valid), "条")
    print(dict(Counter((s["meta"]["source"], s["meta"]["bucket"]) for s in train)))
    print(dict(Counter((s["meta"]["category"], s["meta"]["bucket"]) for s in train if s["meta"]["source"] == "made")))


if __name__ == "__main__":
    main()
