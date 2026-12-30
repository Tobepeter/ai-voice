"""兜底规则：整理结果和原文的重合度太低时退回原文；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/guard.py qwen3.5-4b-4bit
重合度 = 原文去掉口头禅和改口用语后，有多少字仍出现在输出里（按字计数，不看标点、数字和英文）
低于 0.4 时认为模型在回答、执行或删过头，退回原文；这时原文虽然啰嗦，但不会改错意思、也不会漏内容
统计该模型短句、专项和长文切块的全部输出，写入 data/reports/postprocess-evidence/guard.json
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from materials import EVIDENCE, OUT, load_cases

FILLER = re.compile(r"嗯|呃|啊|哈|哦不对|哦不|不对|我是说|应该说|说错了|等一下|那个什么|那个|就是说呢|就是说|怎么说呢|你知道吗|你懂我意思吧|然后呢")
NONCONTENT = re.compile(r"[\s，。！？、；：“”‘’（）()《》\-—…,.!?;:'\"0-9a-zA-Z]")
THRESHOLD = 0.4
# 整理只会越改越短，正常输出最多比原文长几个字；明显变长是模型在重复同一句或自己加内容
MAX_RATIO, MAX_EXTRA = 1.5, 20


def chars(text):
    return Counter(NONCONTENT.sub("", text))


def coverage(source, output):
    want = chars(FILLER.sub("", source))
    return sum((want & chars(output)).values()) / max(1, sum(want.values()))


def limit(source):
    """输出长度上限（字数，也当生成的 token 上限用）"""
    return int(len(source) * MAX_RATIO) + MAX_EXTRA


def rejected(source, output):
    """整理结果不能用，要退回原文：删过头、答非所问，或者写得过长"""
    return coverage(source, output) < THRESHOLD or len(output) > limit(source)


def guarded(source, output):
    return source if rejected(source, output) else output


if __name__ == "__main__":
    name = sys.argv[1]
    rows = []
    for cases in ("cases", "verbose", "request"):
        source = {c["id"]: c["input"] for c in load_cases(cases)}
        suffix = "--fewshot" + ("" if cases == "cases" else f"--{cases}")
        for r in json.loads((OUT / f"{name}{suffix}.json").read_text())["results"]:
            if r["run"] == 0:
                rows.append(dict(set=cases, id=r["id"], coverage=round(coverage(source[r["id"]], r["output"]), 2), output=r["output"]))
    for r in json.loads((OUT / f"long-{name}.json").read_text())["results"]:
        for i, (c, out) in enumerate(zip(r["chunks"], r["runs"]["chunk"]["chunk_outputs"])):
            rows.append(dict(set="long", id=f"{r['id']}#{i + 1}", coverage=round(coverage(c["text"], out), 2), output=out))
    rows.sort(key=lambda x: x["coverage"])
    hits = [r for r in rows if r["coverage"] < THRESHOLD]
    for r in rows[:8]:
        print("退回原文" if r["coverage"] < THRESHOLD else "保留", r["set"], r["id"], r["coverage"], r["output"].replace("\n", " / ")[:40])
    (EVIDENCE / "guard.json").write_text(json.dumps(dict(model=name, threshold=THRESHOLD, total=len(rows), fallback=hits,
                                                         lowest_kept=[r for r in rows if r["coverage"] >= THRESHOLD][:5]),
                                                    indent=2, ensure_ascii=False))
