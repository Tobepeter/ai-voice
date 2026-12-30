"""公开真人录音 215 段（Speechio-Formal 测试集随机抽取，带逐字稿和书面稿）比识别；从项目根运行

FormalASR 权重测完已删，重跑先从 Hugging Face 下到 ~/.cache/ai-voice/trial/
用法：PYTHONPATH=src .temp/playground/mlx-stt/.venv/bin/python scripts/research/stt/real-speech.py 0.6B 1.7B formal
      .venv/bin/python scripts/research/stt/real-speech.py --tidy      1.7B 的识别结果再过一遍在用的整理
      .venv/bin/python scripts/research/stt/real-speech.py --report
看两件事：谁听得准（和逐字稿比）；FormalASR 一步出书面稿，和 1.7B 识别加整理比谁更接近书面稿（书面稿是模型改写的，FormalASR 就是照这种写法训练的，占便宜）
"""
import json
import os
import re
import sys
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
DATA, OUT = Path("data/input/speechio-formal/manifest.json"), Path("data/outputs/real-speech")
REPOS = {"0.6B": "qwen", "1.7B": "mlx-community/Qwen3-ASR-1.7B-8bit", "formal": str(Path.home() / ".cache/ai-voice/trial/FormalASR-1.7B")}


def recognize(name):
    import mlx.core as mx
    import soundfile as sf
    from huggingface_hub import snapshot_download
    from mlx_audio.stt import load
    from opencc import OpenCC
    repo = REPOS[name]
    if repo == "qwen":
        from ai_voice import catalog
        repo = str(catalog.locate("qwen")[1])
    elif not repo.startswith("/"):
        repo = snapshot_download(repo, local_files_only=True)
    model, simple, rows = load(repo), OpenCC("t2s").convert, {}
    for case in json.loads(DATA.read_text()):
        audio, started = sf.read(case["audio"], dtype="float32")[0], time.perf_counter()
        rows[case["id"]] = dict(text=simple(model.generate(audio, max_tokens=256, temperature=0).text), seconds=round(time.perf_counter() - started, 3))
    (OUT / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    print(name, len(rows), "段", round(sum(r["seconds"] for r in rows.values()), 1), "秒，峰值", round(mx.get_peak_memory() / 1024**3, 2), "GiB", flush=True)


def tidy():
    sys.path.insert(0, "scripts/research/postprocess")
    from pipeline import Cleaner
    cleaner = Cleaner(adapter="data/models/postprocess-lora/qwen3.5-4b-v2-step300")
    rows = {}
    for key, row in json.loads((OUT / "1.7B.json").read_text()).items():
        r = cleaner.clean(row["text"]) if row["text"].strip() else dict(output="", total=0)
        rows[key] = dict(text=r["output"], seconds=row["seconds"] + r["total"])
    (OUT / "1.7B+整理.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))


def report():
    import random
    import cn2an
    sys.path.insert(0, "scripts/research/postprocess")
    from model_compare import distance
    from model_groups import same
    digits = lambda m: cn2an.an2cn(m.group()) if len(m.group()) < 9 else m.group()
    norm = lambda s: re.sub(r"[\W_]", "", re.sub(r"\d+", digits, s)).lower().replace("儿", "")  # 数字写法和儿化不算错
    cases, out = json.loads(DATA.read_text()), {p.stem: json.loads(p.read_text()) for p in sorted(OUT.glob("*.json")) if p.stem != "summary"}
    summary, scored = {}, {}
    for name, rows in out.items():
        summary[name] = {}
        for ref in ("verbatim", "formal"):
            pairs = [(norm(c[ref]), norm(rows[str(c["id"])]["text"])) for c in cases]
            total = sum(len(a) for a, _ in pairs)
            errors = [distance(a, b) for a, b in pairs]
            scored[name, ref] = errors, [len(a) for a, _ in pairs]
            rng = random.Random(1)
            boot = sorted(100 * sum(errors[i] for i in p) / sum(len(pairs[i][0]) for i in p) for p in ([rng.randrange(len(pairs)) for _ in pairs] for _ in range(1000)))
            summary[name][ref] = dict(error=round(100 * sum(errors) / total, 2), ci95=[round(boot[25], 2), round(boot[-26], 2)], missing=round(100 * sum(len(a) - same(a, b) for a, b in pairs) / total, 2))
        summary[name]["seconds"] = round(sum(r["seconds"] for r in rows.values()), 1)
        print(name, summary[name])
    summary["对比"] = {}
    for a, b, ref in (("0.6B", "1.7B", "verbatim"), ("1.7B+整理", "formal", "formal")):
        (x, lens), (y, _) = scored[a, ref], scored[b, ref]
        rng = random.Random(1)
        boot = sorted(100 * sum(y[i] - x[i] for i in p) / sum(lens[i] for i in p) for p in ([rng.randrange(len(x)) for _ in x] for _ in range(2000)))
        summary["对比"][f"{b} 减 {a}"] = dict(ref=ref, better=sum(j < i for i, j in zip(x, y)), worse=sum(j > i for i, j in zip(x, y)), ci95=[round(boot[50], 2), round(boot[-51], 2)])
    print(summary["对比"])
    Path("data/reports/stt-evidence/real-speech.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "--tidy":
        tidy()
    elif sys.argv[1] == "--report":
        report()
    else:
        for name in sys.argv[1:]:
            recognize(name)
