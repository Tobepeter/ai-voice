"""长文整理：整段一次处理，对比切块逐块处理再分段；从项目根运行

用法：.venv/bin/python scripts/research/postprocess/longform.py qwen3.5-4b-4bit [--adapter 目录] [--no-shots]
两种方式都用示范对话提示，并复用系统提示词 + 示范的前缀缓存，流程见 pipeline.py
- whole：整段一次交给模型，作为对照
- chunk：按句切块后逐块处理，块之间不传上下文
  规则判断块里有没有列举，在系统提示词末尾告诉模型要不要排成列表；输出和判断不符时追问一轮重来
  分段也用规则：只在块之间断开，话题起头的块和列举块前面另起一段；某块重合度太低时退回原文
两种方式的输出都过一道格式规则：繁体转简体（模型偶尔输出「於」这类字）
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from materials import OUT, load_long
from pipeline import from_args
from scoring import check_long

cleaner, name = from_args(sys.argv[1:])
results = []
for case in load_long():
    src = case["input"]
    text, seconds = cleaner.whole(src)
    runs = {"whole": dict(output=text, total=seconds, chunk_seconds=[seconds])}
    runs["chunk"] = cleaner.clean(src)
    chunks = runs["chunk"].pop("chunks")
    for mode, r in runs.items():
        r["fails"], r["ratio"], r["paragraphs"] = check_long(case, src, r["output"])
        r["tail_seconds"] = r["chunk_seconds"][-1]
        print(name, case["id"], mode, f"total={r['total']}s tail={r['tail_seconds']}s ratio={r['ratio']} paras={r['paragraphs']}",
              r["fails"] or "OK", flush=True)
    results.append(dict(id=case["id"], chars=len(src), chunks=chunks, runs=runs))

(OUT / f"long-{name}.json").write_text(json.dumps(dict(model=dict(cleaner.row, name=name), prefix_tokens=len(cleaner.prefixes[None][0]),
                                                       results=results), indent=2, ensure_ascii=False))
