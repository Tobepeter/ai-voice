"""把各实验的结果整理成看板用的 JSON，写到 data/outputs/showcase/（不进 Git）

从项目根用主环境运行：PYTHONPATH=src:scripts .venv/bin/python scripts/showcase/export.py
哪份原始结果不在就跳过那一页的数据，看板上那页显示「还没有数据」
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

from fair_stt_report import tokens

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/outputs/showcase"
MEDIA = ROOT / ".temp/playground/media"
VAD = ROOT / ".temp/playground/vad-onnx"
GROUPS = ["mixed", "zh", "en", "silence"]


def rel(path):
    """工程内相对路径，看板的开发服务从工程根目录提供文件"""
    path = Path(path)
    return str(path.resolve().relative_to(ROOT)) if path.is_absolute() else str(path)


def align(a, b):
    """编辑距离回溯，合并成 [参考片段, 输出片段, 错误数]，错误数之和等于编辑距离"""
    table = [list(range(len(b) + 1))] + [[i + 1] + [0] * len(b) for i in range(len(a))]
    for i, x in enumerate(a, 1):
        for j, y in enumerate(b, 1):
            table[i][j] = min(table[i - 1][j] + 1, table[i][j - 1] + 1, table[i - 1][j - 1] + (x != y))
    steps, i, j = [], len(a), len(b)
    while i or j:
        if i and j and table[i][j] == table[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            steps.append((a[i - 1], b[j - 1]))
            i, j = i - 1, j - 1
        elif i and table[i][j] == table[i - 1][j] + 1:
            steps.append((a[i - 1], None))
            i -= 1
        else:
            steps.append((None, b[j - 1]))
            j -= 1
    runs = []
    for x, y in reversed(steps):
        if x == y:
            if runs and not runs[-1][2]:
                runs[-1][0].append(x)
            else:
                runs.append([[x], [x], 0])
        elif runs and runs[-1][2]:
            runs[-1][0] += [x] if x else []
            runs[-1][1] += [y] if y else []
            runs[-1][2] += 1
        else:
            runs.append([[x] if x else [], [y] if y else [], 1])
    return [[join(left), join(right) if count else "", count] for left, right, count in runs]


def join(items):
    out = ""
    for item in items:
        if out and re.match(r"[a-z0-9]", item) and re.search(r"[a-z0-9]$", out):
            out += " "
        out += item
    return out


def stt():
    """固定集：每个模型的分组错误率，加上逐条的差异"""
    manifest = json.loads((ROOT / "data/input/fair-stt/manifest.json").read_text())["samples"]
    excluded = {x["case_id"] for x in json.loads((ROOT / "data/input/fair-stt/quality-exclusions.json").read_text())}
    cases = [c for c in manifest if c["case_id"] not in excluded]
    fair = ROOT / "data/outputs/fair-stt"
    sources = [
        ("qwen", "Qwen3-ASR 0.6B", "本机 MLX，日常首选", lambda: json.loads((ROOT / "data/outputs/priority-stt/qwen.json").read_text())["rows"]),
        ("nano", "Fun-ASR-Nano", "本机 CPU，中文质量备用", lambda: rows(fair / "fun-asr-nano--fun-asr-nano-2512--cpu/rows.jsonl")),
        ("sherpa", "SenseVoice INT8", "本机 CPU，极速备用", lambda: rows(fair / "sherpa-onnx--sensevoice-int8-2024-07-17--cpu/rows.jsonl")),
        ("whisper", "Whisper large-v3", "Groq 托管", lambda: rows(ROOT / "data/outputs/groq-fair/whisper-large-v3.jsonl")),
        ("turbo", "Whisper large-v3-turbo", "Groq 托管", lambda: rows(ROOT / "data/outputs/groq-fair/whisper-large-v3-turbo.jsonl")),
    ]
    models, texts = [], {}
    for key, name, note, load in sources:
        try:
            texts[key] = {r["case_id"]: r["text"] for r in load() if r.get("repeat", 0) == 0}
        except FileNotFoundError:
            continue
        models.append(dict(key=key, name=name, note=note))
    items, totals = [], {m["key"]: {g: [0, 0] for g in GROUPS} for m in models}
    for case in cases:
        group = case["group"]
        reference = tokens(case["reference"], group) if group != "silence" else []
        results = {}
        for model in models:
            text = texts[model["key"]].get(case["case_id"], "")
            if group == "silence":
                results[model["key"]] = dict(text=text, errors=len(text), runs=[])
                totals[model["key"]][group][0] += bool(text)
                totals[model["key"]][group][1] += 1
                continue
            runs = align(reference, tokens(text, group))
            errors = sum(r[2] for r in runs)
            results[model["key"]] = dict(text=text, errors=errors, runs=runs)
            totals[model["key"]][group][0] += errors
            totals[model["key"]][group][1] += len(reference)
        items.append(dict(id=case["case_id"], group=group, audio=case["audio"], seconds=case["duration"],
                          reference=case["reference"], results=results))
    for model in models:
        model["scores"] = {g: dict(errors=e, total=t) for g, (e, t) in totals[model["key"]].items()}
    return dict(models=models, cases=items)


def rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def media():
    """8 条真实视频：期望、Qwen 和两个 Whisper 的全文和耗时"""
    result = json.loads((MEDIA / "result.json").read_text())["rows"]
    auto = json.loads((MEDIA / "extra.json").read_text())["fl_auto"]
    samples = yaml.safe_load((ROOT / "configs/media/samples.yaml").read_text())["samples"]
    names = {"qwen": "Qwen3-ASR 0.6B", "whisper-large-v3": "Whisper large-v3", "whisper-large-v3-turbo": "Whisper large-v3-turbo"}
    items = []
    for sample in samples:
        row = result[sample["name"]]
        outputs = []
        for key, name in names.items():
            # bili-fl 是英文视频，Whisper 给了 zh 提示会翻成中文，这里换成自动判断语言的结果
            text = (auto[key] if sample["name"] == "bili-fl" and key in auto else row[key])["text"].strip()
            outputs.append(dict(key=key, name=name, text=text, seconds=row[key].get("seconds")))
        subtitle = ROOT / "data/input/media" / f"{sample['name']}.subtitle.json"
        items.append(dict(name=sample["name"], video=f"data/input/media/{sample['file']}", kind=sample["kind"],
                          expect=sample["expect"], seconds=float(row["duration"]), outputs=outputs,
                          subtitle=rel(subtitle) if subtitle.is_file() else None))
    return dict(items=items)


def vad():
    """7 分钟拼接音频：旧 PyTorch VAD 和现在 onnx VAD 的切段，加上现在 stt 每段的文字"""
    audio = MEDIA / "audio/joined-7min.flac"
    old = json.loads((VAD / "torch.json").read_text())["joined-7min"]["segments"]
    new = json.loads((VAD / "onnx-1500.json").read_text())["joined-7min"]["segments"]
    result = subprocess.run(["stt", "transcribe", str(audio), "--json"], capture_output=True, text=True, timeout=300)
    segments = json.loads(result.stdout)["segments"] if result.returncode == 0 else []
    duration = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(audio)],
                                    capture_output=True, text=True).stdout.strip() or 0)
    return dict(audio=rel(audio), seconds=duration,
                old=[[a / 1000, b / 1000] for a, b in old], vad=[[a / 1000, b / 1000] for a, b in new],
                stt=[dict(start=s["start"], end=s["end"], text=s["text"]) for s in segments])


def tidy():
    """后处理：短句三组用例、长口述和规则层，原话、期望、现在的输出"""
    conf = ROOT / "configs/postprocess"
    run = json.loads((ROOT / "data/outputs/postprocess/pipeline-qwen3.5-4b-4bit+qwen3.5-4b-v2-step300.json").read_text())
    sets = []
    for name, title in [("cases", "通用短句"), ("verbose", "啰嗦口语"), ("request", "像请求的话")]:
        outputs = {c["id"]: c for c in run[name]}
        categories = []
        for category in yaml.safe_load((conf / f"{name}.yaml").read_text())["categories"]:
            cases = []
            for case in category["cases"]:
                got = outputs.get(case["id"])
                if got:
                    cases.append(dict(id=case["id"], input=case["input"], expect=case["expect"], output=got["output"],
                                      fails=got["fails"], fallback=any(got.get("fallback", []))))
            categories.append(dict(key=category["key"], name=category["name"], rule=category.get("expect", ""), cases=cases))
        sets.append(dict(key=name, title=title, categories=categories))
    long = json.loads((ROOT / "data/outputs/postprocess/long-qwen3.5-4b-4bit+qwen3.5-4b-v2-step300.json").read_text())["results"]
    inputs = {c["id"]: c for c in yaml.safe_load((conf / "long.yaml").read_text())["cases"]}
    longs = [dict(id=r["id"], topic=inputs[r["id"]].get("topic", ""), input=inputs[r["id"]]["input"],
                  output=r["runs"]["chunk"]["output"], fails=r["runs"]["chunk"]["fails"]) for r in long if r["id"] in inputs]
    sys.path.insert(0, str(ROOT / "scripts/research/postprocess"))
    import rules_eval
    return dict(sets=sets, long=longs, rules=rules_eval.evaluate())


def tts():
    """TTS 试听：克隆同一段话、CosyVoice3 的各种控制、Qwen3-TTS 声音设计"""
    out = ROOT / "data/outputs"
    groups = []

    def sample(wav, title, **extra):
        meta = json.loads(wav.with_suffix(".json").read_text()) if wav.with_suffix(".json").is_file() else {}
        reference = meta.get("prompt_wav")
        if reference and not Path(reference).is_file():
            # 参考录音的目录后来改过名（user-tobe → user），按文件名找回来
            found = sorted((ROOT / "data/input/voice-cloning/refs").rglob(Path(reference).name))
            reference = found[0] if found else None
        text = meta.get("target_text_content")
        if not text and meta.get("target_text") and Path(meta["target_text"]).is_file():
            text = Path(meta["target_text"]).read_text().strip()
        return dict(title=title, audio=rel(wav), text=text or extra.pop("text", ""),
                    instruction=clean(meta.get("instruction_content")), reference=rel(reference) if reference else None, **extra)

    clones = []
    for wav, title in [(out / "cosyvoice/user/zh-basic.tobe-voice.auto.wav", "CosyVoice2"),
                       (out / "qwen3-tts/user/zh-basic.tobe-voice.0.6b.wav", "Qwen3-TTS 0.6B"),
                       (out / "qwen3-tts/user/zh-basic.tobe-voice.1.7b.wav", "Qwen3-TTS 1.7B")]:
        if wav.is_file():
            clones.append(sample(wav, title))
    for wav in sorted((out / "cosyvoice3/user/zero-shot").glob("*.wav")):
        clones.append(sample(wav, f"CosyVoice3 · {wav.stem}"))
    groups.append(dict(key="clone-user", title="克隆你的声音", note="同一段参考录音，几个模型说同一段话", samples=clones))
    public = []
    for wav, title in [(out / "cosyvoice/aishell3-SSB0005/zh-basic.ref10s.wav", "CosyVoice2 · 10 秒参考"),
                       (out / "cosyvoice/aishell3-SSB0005/zh-basic.ref27s.wav", "CosyVoice2 · 27 秒参考"),
                       (out / "qwen3-tts/aishell3-SSB0005/zh-basic.ref10s.0.6b.wav", "Qwen3-TTS 0.6B · 10 秒参考"),
                       (out / "qwen3-tts/aishell3-SSB0005/zh-basic.ref10s.1.7b.wav", "Qwen3-TTS 1.7B · 10 秒参考")]:
        if wav.is_file():
            public.append(sample(wav, title))
    groups.append(dict(key="clone-public", title="克隆公开录音", note="AISHELL-3 的一位说话人", samples=public))
    for folder, title, note in [("instruct", "CosyVoice3 · 指令控制", "用一句话指定情绪、方言、风格"),
                                ("fine-grained", "CosyVoice3 · 细粒度控制", "在文本里插笑声、呼吸、强调"),
                                ("multilingual", "CosyVoice3 · 多语种", "用你的声音说别的语言"),
                                ("cross-lingual", "CosyVoice3 · 跨语种", "")]:
        wavs = sorted((out / "cosyvoice3/user" / folder).glob("*.wav"))
        groups.append(dict(key=f"cosy3-{folder}", title=title, note=note, samples=[sample(w, w.stem) for w in wavs]))
    # 分两批跑的（角色、口播解说），run-results.json 只有后一批，所以读每个目录自己的 audition.json
    items = []
    for meta in sorted((out / "qwen3-tts-voice-design").glob("*/audition.json")):
        r = json.loads(meta.read_text())
        if meta.with_suffix(".wav").is_file():
            items.append(dict(title=r["name"], audio=rel(meta.with_suffix(".wav")), text=r["text"], instruction=r["instruct"], reference=None))
    groups.append(dict(key="voice-design", title="Qwen3-TTS · 声音设计", note="不给参考录音，用文字描述造一个声音", samples=items))
    return dict(groups=[g for g in groups if g["samples"]])


def tts_eval():
    """TTS 横评：configs/tts/cases.yaml 的每条，各模型生成的语音、转回的文字、错误数、相似度、耗时"""
    conf = yaml.safe_load((ROOT / "configs/tts/cases.yaml").read_text())
    folder = ROOT / "data/outputs/tts-eval"
    names = {"qwen3": "Qwen3-TTS 1.7B", "qwen3-design": "Qwen3-TTS 1.7B 声音设计", "omnivoice": "OmniVoice",
             "voxcpm2": "VoxCPM2", "indextts": "IndexTTS 2.5 8bit", "indextts-fp16": "IndexTTS 2.5 fp16"}
    models, results = [], {}
    for key, name in names.items():
        path = folder / key / "scores.jsonl"
        if not path.is_file():
            continue
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        models.append(dict(key=key, name=name, load_seconds=rows[0].get("load_seconds") if rows else None))
        for row in rows:
            results.setdefault(f"{row['group']}/{row['id']}", {})[key] = {k: row.get(k) for k in
                ("audio", "heard", "errors", "total", "similarity", "seconds", "audio_seconds", "rtf", "error")}
    root = conf["seed_root"]
    groups = []
    for group in conf["groups"]:
        cases = []
        for case in group["cases"]:
            prompt = case.get("prompt") or group.get("prompt")
            if prompt and prompt.startswith("prompt-wavs/"):
                prompt = f"{root}/{prompt}"
            cases.append(dict(id=case["id"], text=case["text"], expect=case.get("expect"), instruct=case.get("instruct"),
                              prompt=prompt, results=results.get(f"{group['key']}/{case['id']}", {})))
        groups.append(dict(key=group["key"], name=group["name"], look=group["look"], cases=cases))
    return dict(models=models, groups=groups)


def clean(text):
    if not text:
        return None
    return text.replace("You are a helpful assistant.", "").replace("<|endofprompt|>", "").strip() or None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, build in [("stt", stt), ("media", media), ("vad", vad), ("tidy", tidy), ("tts", tts), ("tts-eval", tts_eval)]:
        try:
            data = build()
        except (FileNotFoundError, KeyError, json.JSONDecodeError) as error:
            print(f"跳过 {name}：{error}")
            continue
        (OUT / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False))
        print(f"写出 {name}.json")


if __name__ == "__main__":
    main()
