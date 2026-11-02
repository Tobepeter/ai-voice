"""生成 LoRA 训练候选：公开数据筛选 + 自制样本，再去掉和测试物料相近的；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/lora_data.py
配置见 configs/postprocess/lora.yaml。公开数据下载到 data/input/postprocess-lora/ 并按 sha256 核对，
候选写入 data/outputs/postprocess/lora/candidates.jsonl，每条有 id、source（cs2w / textrewrite / made）、category、input、target
"""
import difflib
import hashlib
import json
import random
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from chunking import split_sentences
from materials import CONF, OUT, load_cases, load_long

INPUT = Path("data/input/postprocess-lora")
LORA = OUT / "lora"
PUNCT = re.compile(r"[\s，。！？、；：“”‘’（）()《》\-—…,.!?;:'\"]")
QUESTION = re.compile(r"[吗呢？?]$|什么|哪|谁|怎么|几")
SLOT = re.compile(r"\{([a-z_]+?)(\d*)\}")
cfg = yaml.safe_load((CONF / "lora.yaml").read_text())
rng = random.Random(cfg["seed"])


def fetch(name, spec):
    path = INPUT / f"{name}-{Path(spec['url']).name}"
    if not path.exists():
        INPUT.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(spec["url"], path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != spec["sha256"]:
        raise SystemExit(f"{path} sha256 不一致：{digest}")
    return path


def chars(text):
    return Counter(PUNCT.sub("", text))


def strength(src, tgt):
    """字数比、输出里原文没有的新字比例"""
    s, t = chars(src), chars(tgt)
    return sum(t.values()) / max(1, sum(s.values())), sum((t - s).values()) / max(1, sum(t.values()))


def usable(src, tgt):
    ratio, novel = strength(src, tgt)
    lo, hi = cfg["filter"]["ratio"]
    return (lo <= ratio <= hi and novel <= cfg["filter"]["novel_max"] and "<" not in tgt
            and PUNCT.sub("", src) != PUNCT.sub("", tgt)
            and not (re.search(r"\d", tgt) and not re.search(r"\d", src)))


def end_punct(text):
    text = text.strip()
    return text if text[-1:] in "。！？…" else text + ("？" if text.endswith(("吗", "呢")) else "。")


def disfluency(row):
    """CS2W 标注里删掉的片段和后面的话比较：restart 是重新起头换了说法，repeat 是原样重复，没有返回 None"""
    content, kinds = row["content"], set()
    for m in re.finditer(r"2{2,}", row["disfluency_label"]):
        span, after = content[m.start():m.end()], content[m.end():].lstrip("，, ")
        if after.startswith(span):
            kinds.add("repeat")
        elif after[:2] == span[:2]:
            kinds.add("restart")
    return "restart" if "restart" in kinds else "repeat" if kinds else None


def cs2w():
    spec = cfg["sources"]["cs2w"]
    rows = [json.loads(line) for name, f in spec["files"].items() for line in fetch(f"cs2w-{name}", f).read_text().splitlines()]
    rows = [r for r in rows if usable(r["content"], r["ref"])]
    groups = {}
    for r in rows:
        kind = disfluency(r)
        groups.setdefault(kind if kind == "restart" else "question" if QUESTION.search(r["content"]) else kind or "general", []).append(r)
    for g in groups.values():
        rng.shuffle(g)
    picked = [("restart", r) for r in groups.get("restart", [])]
    for kind, n in spec["quota"].items():
        picked += [(kind, r) for r in groups.get(kind, [])[:n]]
    rest = [("general", r) for kind in ("general", "repeat", "question") for r in groups.get(kind, [])[spec["quota"].get(kind, 0):]]
    rng.shuffle(rest)
    picked = (picked + rest)[:spec["take"]]
    return [dict(id=f"cs2w-{r['id']}", source="cs2w", category=kind, input=r["content"], target=end_punct(r["ref"]))
            for kind, r in picked], len(rows)


def textrewrite():
    spec = cfg["sources"]["textrewrite"]
    rows = json.loads(fetch("textrewrite", spec["files"]["all"]).read_text())
    rows = [(i, r) for i, r in enumerate(rows)
            if len(r["transcript"]) <= spec["max_chars"] and usable(r["transcript"], r["rewritten"])
            and r["transcript"].strip()[-1:] in "。？！" and r["rewritten"].strip()[-1:] == r["transcript"].strip()[-1:]]
    rng.shuffle(rows)
    return [dict(id=f"textrewrite-{i}", source="textrewrite", category="general", input=r["transcript"].strip(),
                 target=end_punct(r["rewritten"])) for i, r in rows[:spec["take"]]], len(rows)


def fill(pattern):
    values = {}
    for base, suffix in dict.fromkeys(SLOT.findall(pattern["input"] + pattern["target"])):
        used = {v for (b, _), v in values.items() if b == base}
        values[base, suffix] = rng.choice([v for v in cfg["slots"][base] if v not in used])
    sub = lambda text: SLOT.sub(lambda m: values[m.group(1), m.group(2)], text)
    return sub(pattern["input"]), sub(pattern["target"])


def made():
    out = []
    for key, spec in cfg["made"].items():
        seen = set()
        for _ in range(spec["count"] * 50):
            if len(seen) >= spec["count"]:
                break
            src, tgt = fill(rng.choice(spec["patterns"]))
            if src not in seen:
                seen.add(src)
                out.append(dict(id=f"made-{key}-{len(seen):03d}", source="made", category=key, input=src, target=tgt))
    return out


def test_texts():
    texts = [c["input"] for name in ("cases", "verbose", "request") for c in load_cases(name)]
    texts += [s for case in load_long() for s in split_sentences(case["input"])]
    return [PUNCT.sub("", t) for t in texts]


def near_test(text, tests):
    key = PUNCT.sub("", text)
    for t in tests:
        m = difflib.SequenceMatcher(None, key, t, autojunk=False)
        if m.real_quick_ratio() >= 0.8 and m.quick_ratio() >= 0.8 and m.ratio() >= 0.8:
            return True
    return False


def main():
    public_cs2w, cs2w_ok = cs2w()
    public_tr, tr_ok = textrewrite()
    rows = public_cs2w + public_tr + made()
    tests = test_texts()
    kept = [r for r in rows if not near_test(r["input"], tests)]
    LORA.mkdir(parents=True, exist_ok=True)
    with (LORA / "candidates.jsonl").open("w") as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"CS2W 筛选后 {cs2w_ok} 条，取 {len(public_cs2w)}；TextRewrite 筛选后 {tr_ok} 条，取 {len(public_tr)}")
    print(f"和测试物料相近被去掉 {len(rows) - len(kept)} 条：", Counter(r["category"] for r in rows if r not in kept))
    print("候选", len(kept), "条：", dict(Counter((r["source"], r["category"]) for r in kept)))


if __name__ == "__main__":
    main()
