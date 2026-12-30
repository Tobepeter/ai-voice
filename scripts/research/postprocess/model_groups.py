"""不带 LoRA 的原版模型，按场景分组比整理质量；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/model_groups.py qwen3.5-4b-4bit   每个模型跑一次，可同时跑
      .venv/bin/python scripts/research/postprocess/model_groups.py --report          汇总
题目都是公开材料，没用来调过提示词：CS2W 测试集、TextRewrite 讲座转写（人工改写）、WenetSpeech-Formal / Speechio-Formal（参考答案由模型改写）
条件：full 是在用的完整流程；neutral 是同样的示范，系统提示换成一句中性提示，看结果有多依赖为 Qwen 调的提示词
"""
import difflib
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lora_data import disfluency
from materials import EVIDENCE, OUT
from model_compare import NEUTRAL, distance, plain

LABELS = dict(repeat="口吃重复", restart="改口、重新起头", wording="口语词、语病", lecture="长讲解", mixed="中英夹杂", number="带数字",
              meeting="会议原话", video="视频原话", clean="本来就通顺")
SHOTS_NEUTRAL = ("repeat", "restart", "lecture")
WORD = re.compile(r"[A-Za-z][A-Za-z0-9.+_-]*|\d+(?:\.\d+)?|[零一二三四五六七八九十百千万两]{2,}")


def groups():
    rng, out = random.Random(11), {k: [] for k in LABELS}
    source = Path("data/input/postprocess-lora")
    for line in (source / "cs2w-test-test.jsonl").read_text().splitlines():
        row = json.loads(line)
        if len(row["content"]) < 8 or row["id"] == 253:  # 253 的参考答案和原文对不上
            continue
        key = disfluency(row) or ("wording" if row["grammatical_error_num"] or row["colloquial_word_num"] else None)
        if key:
            out[key].append((row["content"], row["ref"]))
    for row in json.loads((source / "textrewrite-TextRewrite.json").read_text()):
        text, ref = row["transcript"].strip(), row["rewritten"].strip()
        if not 40 <= len(text) <= 200 or not 0.6 <= len(ref) / len(text) <= 1.1 or plain(text) == plain(ref):
            continue
        key = "mixed" if len(re.findall(r"[A-Za-z]{2,}", ref)) >= 2 else "number" if len(re.findall(r"\d+|[零一二三四五六七八九十百千万]{2,}", ref)) >= 2 else "lecture" if len(text) >= 80 else "clean"
        out[key].append((ref, ref) if key == "clean" else (text, ref))
    for name, rows in json.loads(Path("data/input/postprocess-compare/formal.json").read_text()).items():
        for row in rows:
            if len(row["original_text"]) >= 15:
                out["meeting" if row["split"] == "test-meeting" else "video"].append((row["original_text"], row["target_text"]))
    limit = dict(repeat=100, restart=100, wording=80, lecture=60, mixed=80, number=60, meeting=80, video=80, clean=60)
    return {k: rng.sample(v, min(limit[k], len(v))) for k, v in out.items()}


def run(name):
    from pipeline import PROMPTS, Cleaner
    result, data = {}, groups()
    PROMPTS["neutral"] = dict(PROMPTS["full"], system=lambda: NEUTRAL)
    for mode in ("full", "neutral"):
        cleaner = Cleaner(name, prompt=mode)
        for key, rows in data.items():
            if mode == "full" or key in SHOTS_NEUTRAL:
                result[f"{mode}/{key}"] = [cleaner.clean(text)["output"] for text, _ in rows]
                print(name, mode, key, len(rows), flush=True)
    (OUT / f"groups-{name}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))


def same(a, b):
    return sum(m.size for m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())


def measure(text, ref, output):
    text, ref, output = plain(text), plain(ref), plain(output)
    extra = len(output) - same(ref, output)
    invented = min(extra, len(output) - same(text, output))
    facts = [w for w in {x.lower() for x in WORD.findall(ref)} if w in text]
    return dict(error=distance(ref, output), chars=len(ref), missing=len(ref) - same(ref, output), left=extra - invented, invented=invented,
                facts=len(facts), lost=sum(w not in output for w in facts))


def report(names=("qwen3.5-4b-4bit", "spark-x2.6-4b-4bit")):
    outputs, data, summary, pooled = [json.loads((OUT / f"groups-{n}.json").read_text()) for n in names], groups(), {}, {"full": [[], []], "neutral": [[], []]}
    for label in outputs[0]:
        mode, key = label.split("/")
        m = [[measure(t, r, o) for (t, r), o in zip(data[key], out[label])] for out in outputs]
        for side in (0, 1):
            pooled[mode][side] += m[side]
        summary[label] = summarize(m, names)
    for mode, m in pooled.items():
        summary[f"{mode}/all"] = summarize(m, names)
    (EVIDENCE / "model-groups.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    for k, v in summary.items():
        print(k, v["count"], "|", *(f"{n[:5]} 错{x['error']} 漏{x['missing']} 没删净{x['left']} 自己加{x['invented']} 丢词{x['lost']}/{x['facts']}" for n, x in v["models"].items()), "| 胜", v["wins"], "区间", v["ci95"])


def summarize(m, names):
    pct = lambda rows, k: round(100 * sum(r[k] for r in rows) / sum(r["chars"] for r in rows), 1)
    a, b = m
    rng, diffs = random.Random(1), []
    for _ in range(2000):
        pick = [rng.randrange(len(a)) for _ in a]
        diffs.append(100 * sum(b[i]["error"] - a[i]["error"] for i in pick) / sum(a[i]["chars"] for i in pick))
    diffs.sort()
    return dict(count=len(a), wins=[sum(x["error"] < y["error"] for x, y in zip(a, b)), sum(x["error"] > y["error"] for x, y in zip(a, b))], ci95=[round(diffs[50], 1), round(diffs[-51], 1)],
                models={n: dict({k: pct(rows, k) for k in ("error", "missing", "left", "invented")}, lost=sum(r["lost"] for r in rows), facts=sum(r["facts"] for r in rows)) for n, rows in zip(names, m)})


if __name__ == "__main__":
    if sys.argv[1] == "--list":
        print({k: len(v) for k, v in groups().items()})
    else:
        report() if sys.argv[1] == "--report" else run(sys.argv[1])
