"""新候选和在用方案同题比较：分场景公开材料 591 句（model_groups.py）加自制 82 条短句、6 条长口述；从项目根运行

候选权重测完已删，重跑先下到 CONFIGS 里写的位置
用法：.venv/bin/python scripts/research/postprocess/model_trial.py <配置名> [--limit 每组条数]
      .venv/bin/python scripts/research/postprocess/model_trial.py --report
通用模型走在用的完整流程；专门训练过的整理模型用它自己的提示词，不带示范，长文只用我们的切块
GGUF 模型用 llama-server 跑，脚本自己启动和关闭；环境变量 LLAMA_SERVER 可以指定别的版本（MiniCPM5 MoE 要 b13837 这样的新版）
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from materials import EVIDENCE, OUT, load_cases, load_long

TRIAL = Path.home() / ".cache/ai-voice/trial"
POLISH = "你是语音输入文字整理器。把用户的语音转写原文整理为通顺书面语：删口头禅、重复和改口前的内容，补全标点，保留原意和英文术语。若开头提供 <glossary> 词表，按词表修正对应术语，不输出标签。只输出整理后的文字，不要回答问题、不要解释。"
REFINER = "将中文口语转写改写为正式、自然的书面语。保持原意，不添加原文没有的信息，只输出改写后的文本。"
CONFIGS = {
    "lora": dict(label="在用：Qwen3.5 4B + LoRA", name="qwen3.5-4b-4bit", adapter="data/models/postprocess-lora/qwen3.5-4b-v2-step300"),
    "gemma": dict(label="Gemma 4 E4B", path=TRIAL / "gemma-4-e4b-it-4bit"),
    "minicpm": dict(label="MiniCPM5-15B-A2.5B", gguf=TRIAL / "MiniCPM5-15B-A2.5B-GGUF/MiniCPM5-15B-A2.5B-Q4_K_M.gguf"),
    "polish": dict(label="dictation-polish 1.7B", gguf=TRIAL / "qwen3-1.7b-dictation-polish-GGUF/qwen3-1.7b-lora-v2_1-dpo-q6_k.gguf", system=POLISH),
    "refiner": dict(label="ASR-Refiner 4B", path=TRIAL / "Qwen3-ASR-Refiner-4B-4bit", system=REFINER),
}
PORT = 18190


def build(key):
    """返回整理器和要在最后关掉的进程"""
    from pipeline import PROMPTS, Cleaner
    config = CONFIGS[key]
    prompt = "full"
    if system := config.get("system"):
        prompt = "own"
        PROMPTS["own"] = dict(system=lambda: system, list=None, prose=None)
    if "gguf" not in config:
        return Cleaner(config.get("name", key), config.get("adapter"), prompt == "full", prompt, path=str(config["path"]) if "path" in config else None), None
    server = subprocess.Popen([os.environ.get("LLAMA_SERVER", "llama-server"), "-m", str(config["gguf"]), "--port", str(PORT), "-ngl", "99", "-c", "8192", "-np", "1", "--jinja"],
                              stdout=subprocess.DEVNULL, stderr=open(OUT / f"trial-{key}.server.log", "w"))
    for _ in range(180):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2)
            break
        except OSError:
            if server.poll() is not None:
                raise SystemExit("llama-server 启动失败，看 " + str(OUT / f"trial-{key}.server.log"))
            time.sleep(1)

    class Remote(Cleaner):
        def __init__(self):
            from materials import load_shots
            self.shots = [m for s in load_shots() for m in ({"role": "user", "content": s["input"]}, {"role": "assistant", "content": s["output"]})] if prompt == "full" else []
            p = PROMPTS[prompt]
            self.system, self.hints = p["system"]().rstrip(), {True: p["list"], False: p["prose"], None: None}

        def generate(self, messages, hint=None, max_tokens=1024):
            body = dict(messages=messages, temperature=0, max_tokens=max_tokens, cache_prompt=True, chat_template_kwargs=dict(enable_thinking=False))
            started = time.perf_counter()
            request = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
            text = json.load(urllib.request.urlopen(request, timeout=300))["choices"][0]["message"]["content"] or ""
            return text.strip(), round(time.perf_counter() - started, 3)
    return Remote(), server


def run(key, limit):
    from chunking import paragraph, split
    from model_groups import groups
    cleaner, server = build(key)
    own = "system" in CONFIGS[key]

    def clean(text, long=False):
        """自带提示词的模型：短文整条给它，长口述按我们的切块逐块给，都不追问、不兜底"""
        if not own:
            r = cleaner.clean(text)
            return r["output"], r["total"]
        chunks = split(text) if long else [dict(text=text)]
        outs = [cleaner.whole(c["text"]) for c in chunks]
        return paragraph(chunks, [o for o, _ in outs]) if long else outs[0][0], sum(s for _, s in outs)

    try:
        clean("嗯，那个，我们明天再聊吧")
        result = {}
        for name, rows in groups().items():
            result[name] = [clean(text) for text, _ in rows[:limit]]
            print(key, name, len(result[name]), flush=True)
        for name in ("cases", "verbose", "request"):
            result[name] = {c["id"]: clean(c["input"]) for c in load_cases(name)[:limit]}
        result["long"] = {c["id"]: clean(c["input"], True) for c in load_long()[:limit]}
        if not limit:
            (OUT / f"trial-{key}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))
        else:
            for name in ("repeat", "mixed"):
                print(name, *[o for o, _ in result[name][:3]], sep="\n  ")
        print(key, "完成", flush=True)
    finally:
        if server:
            server.terminate()


def trained():
    """LoRA 训练和验证用过的原文；在用方案见过的题不计分"""
    from model_compare import plain
    rows = [json.loads(line) for name in ("train", "valid") for line in (OUT / f"lora/data/{name}.jsonl").read_text().splitlines()]
    return {plain(m["content"]) for row in rows for m in row["messages"] if m["role"] == "user"}


def report():
    import statistics
    from model_compare import plain
    from model_groups import groups, measure, summarize
    from scoring import check, check_long
    data, scores = groups(), {}
    blocks = {"短口语": ("repeat", "restart", "wording"), "没标点的原话": ("meeting", "video"), "长讲解、中英夹杂": ("lecture", "mixed", "number"), "本来就通顺": ("clean",), "全部": tuple(data)}
    outputs = {k: json.loads(p.read_text()) for k in CONFIGS if (p := OUT / f"trial-{k}.json").exists()}
    for key, name in (("base", "qwen3.5-4b-4bit"), ("spark", "spark-x2.6-4b-4bit")):  # 上一轮两个原版的结果
        outputs[key] = {k.removeprefix("full/"): [(o, 0) for o in v] for k, v in json.loads((OUT / f"groups-{name}.json").read_text()).items() if k.startswith("full/")}
    seen = trained()
    measured = {k: {g: [measure(t, r, o) for (t, r), (o, _) in zip(rows, out[g]) if plain(t) not in seen] for g, rows in data.items()} for k, out in outputs.items()}
    print("计分句数", {g: len(rows) for g, rows in measured["lora"].items()})
    for key, out in outputs.items():
        row = dict(label=CONFIGS.get(key, {}).get("label") or dict(base="Qwen3.5 4B 原版", spark="Spark-X2.6 4B 原版")[key])
        for block, names in blocks.items():
            pair = [[m for g in names for m in measured[k][g]] for k in ("lora", key)]
            s = summarize(pair, ("lora", key))
            row[block] = dict(s["models"][key], wins_lora_vs_this=s["wins"], ci95=s["ci95"])
        if "cases" in out:
            row["自制短句"] = {n: sum(not check(c, out[n][c["id"]][0]) for c in load_cases(n)) for n in ("cases", "verbose", "request")}
            row["长口述"] = sum(not check_long(c, c["input"], out["long"][c["id"]][0])[0] for c in load_long())
            row["短句中位秒"] = round(statistics.median(s for n in ("cases", "verbose") for _, s in out[n].values()), 2)
        scores[key] = row
        print(row["label"], {b: (row[b]["error"], "漏", row[b]["missing"], "没删净", row[b]["left"], "加", row[b]["invented"], "丢词", row[b]["lost"], "胜负", row[b]["wins_lora_vs_this"], row[b]["ci95"]) for b in blocks},
              row.get("自制短句"), row.get("长口述"), row.get("短句中位秒"), sep="\n   ")
    (EVIDENCE / "model-trial.json").write_text(json.dumps(scores, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", nargs="?", choices=list(CONFIGS))
    ap.add_argument("--limit", type=int)
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    report() if args.report else run(args.config, args.limit)
