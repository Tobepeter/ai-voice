"""把各实验的结果整理成看板用的 JSON，写到 data/outputs/showcase/（不进 Git）

从项目根用主环境运行：PYTHONPATH=src:scripts .venv/bin/python scripts/showcase/export.py
哪份原始结果不在就跳过那一页的数据，看板上那页显示「还没有数据」
"""
from __future__ import annotations

import difflib
import json
import re
import shutil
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
        ("qwen17", "Qwen3-ASR 1.7B", "本机 MLX", lambda: [r for r in json.loads((ROOT / "data/outputs/qwen-size/result.json").read_text())["fixed"] if r["model"] == "1.7B"]),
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


def stt_size():
    """真人录音：0.6B 和 1.7B 写得不一样的句子，按 judge.json 里的判断分组。录音复制到 data/outputs 下给页面播放"""
    folder = ROOT / "data/outputs/qwen-size"
    judge = json.loads((folder / "judge.json").read_text())
    result = json.loads((folder / "result.json").read_text())["recordings"]
    (folder / "audio").mkdir(exist_ok=True)
    plain = lambda text: re.sub(r"[\W_]", "", text).lower()
    cases = []
    for row in result:
        verdict = judge.get(row["id"][:8])
        if not verdict:
            continue
        audio = folder / "audio" / f"{row['id']}.wav"
        if not audio.is_file():
            shutil.copyfile(row["audio"], audio)
        small, large = (row["results"][f"{name}/hot"]["text"].replace("\n", " ") for name in ("0.6B", "1.7B"))
        # 只差标点、大小写的地方不算不同
        runs = [[left, right, plain(left) != plain(right)] for left, right in align_chars(small, large)]
        cases.append(dict(id=row["id"], audio=rel(audio), verdict=verdict, runs=runs))
    return dict(total=len(result), cases=cases)


def align_chars(a, b):
    """按字比较两段文字，返回 [左边, 右边]"""
    return [[a[i:j], b[k:m]] for _, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()]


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


def tts_ref_length():
    """参考录音录多长：configs/tts/ref-length.yaml 每组（说话人 × 秒数）各模型的错误率、相似度、RTF"""
    conf = yaml.safe_load((ROOT / "configs/tts/ref-length.yaml").read_text())
    folder = ROOT / "data/outputs/tts-ref-length"
    names = {"qwen3": "Qwen3-TTS 1.7B", "voxcpm2": "VoxCPM2", "omnivoice": "OmniVoice"}
    groups = {group["key"]: group for group in conf["groups"]}
    rows = []
    for key, name in names.items():
        path = folder / key / "scores.jsonl"
        if not path.is_file():
            continue
        scored = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        for speaker in dict.fromkeys(group["speaker"] for group in conf["groups"]):
            cells = {}
            for group in (g for g in conf["groups"] if g["speaker"] == speaker):
                part = [r for r in scored if r["group"] == group["key"] and "error" not in r]
                if not part:
                    continue
                sims = [r["similarity"] for r in part if r.get("similarity") is not None]
                cells[str(group["seconds"])] = dict(
                    errors=sum(r["errors"] for r in part), total=sum(r["total"] for r in part),
                    similarity=round(sum(sims) / len(sims), 3) if sims else None,
                    rtf=round(sum(r["seconds"] for r in part) / sum(r["audio_seconds"] for r in part), 2),
                    actual=group["actual"], sentences=group["sentences"])
            label = next(g["name"].split()[0] for g in conf["groups"] if g["speaker"] == speaker)
            rows.append(dict(model=key, name=name, speaker=speaker, label=label, cells=cells))
    lengths = sorted({group["seconds"] for group in groups.values()})
    return dict(lengths=lengths, rows=rows)


def tts_gsv():
    """训练专属声线：GPT-SoVITS 训练前后，和另外三家在同一档参考（女声 10 秒）放一起比"""
    rows = []
    for key, name, folder in [("gsv-zero", "GPT-SoVITS v2ProPlus（不训练）", "tts-gsv"), ("gsv-1min", "GPT-SoVITS v2ProPlus（1 分钟训练）", "tts-gsv"),
                              ("qwen3", "Qwen3-TTS 1.7B", "tts-ref-length"), ("voxcpm2", "VoxCPM2", "tts-ref-length"), ("omnivoice", "OmniVoice", "tts-ref-length")]:
        path = ROOT / "data/outputs" / folder / key / "scores.jsonl"
        if not path.is_file():
            continue
        part = [r for r in map(json.loads, path.read_text().splitlines()) if r.get("group") == "SSB0005-10s" and "error" not in r]
        if not part:
            continue
        sims = [r["similarity"] for r in part if r.get("similarity") is not None]
        rows.append(dict(key=key, name=name, errors=sum(r["errors"] for r in part), total=sum(r["total"] for r in part),
                         similarity=round(sum(sims) / len(sims), 3), rtf=round(sum(r["seconds"] for r in part) / sum(r["audio_seconds"] for r in part), 2)))
    return dict(rows=rows)


# 配音声音按来源分组，也是看板上的顺序（短视频的来源也以 Qwen3-TTS 开头，要排在「角色」前面先匹配）
KIND = {"Qwen3-TTS 声音设计（短视频）": "短视频", "Qwen3-TTS 声音设计（搞笑角色）": "搞笑", "MSceneSpeech": "播报", "Qwen3-TTS": "角色", "CSEMOTIONS": "情绪", "InstructTTSEval": "影视"}


def tts_scene():
    """配音场景：configs/tts/scene.yaml 每个现成声音的参考录音、台词，和两家克隆出来的语音、错字数、相似度"""
    conf = yaml.safe_load((ROOT / "configs/tts/scene.yaml").read_text())
    names = {"qwen3": "Qwen3-TTS 1.7B", "voxcpm2": "VoxCPM2"}
    scored = {}
    for key in names:
        path = ROOT / "data/outputs/tts-scene" / key / "scores.jsonl"
        if path.is_file():
            scored[key] = {r["id"]: r for r in map(json.loads, path.read_text().splitlines()) if "error" not in r}
    voices = []
    for case in [case for group in conf["groups"] for case in group["cases"]]:
        outputs = [dict(model=key, name=names[key], audio=rows[case["id"]]["audio"], errors=rows[case["id"]]["errors"],
                        similarity=rows[case["id"]]["similarity"]) for key, rows in scored.items() if case["id"] in rows]
        voices.append(dict(id=case["id"], name=case["name"], source=case["source"], kind=next(v for k, v in KIND.items() if case["source"].startswith(k)),
                           ref=case["prompt"], ref_text=case["prompt_text"], text=case["text"], outputs=outputs))
    order = list(KIND.values())
    return dict(voices=sorted(voices, key=lambda voice: order.index(voice["kind"])))


HEARD = ("strong", "plausible")   # earshot 说「是」的两档


def sound():
    """earshot 音效：做音效（configs/sound/make.yaml，scripts/research/sound/make_eval.py）和听声音
    （configs/sound/listen.yaml，listen_eval.py，ESC-50 真录音）的结果与统计"""
    conf = yaml.safe_load((ROOT / "configs/sound/make.yaml").read_text())
    made = json.loads((ROOT / "data/outputs/sound/make/results.json").read_text())
    names = {g["key"]: g["name"] for g in conf["groups"]}
    off = set(conf.get("off_topic", []))
    make = [dict(r, group_name=names[r["group"]], on_topic=r["made"] and r["id"] not in off) for r in made]

    res = json.loads((ROOT / "data/outputs/sound/listen/results.json").read_text())
    listen = {}
    if "match" in res:
        rows = res["match"]
        rate = {k: round(sum(r["verdict"] in HEARD for r in rows if r["kind"] == k) / max(1, sum(r["kind"] == k for r in rows)), 3)
                for k in ("right", "near", "far")}
        # 逐条：每条录音三句描述的判定放一行
        clips = {}
        for r in rows:
            clips.setdefault(r["file"], dict(file=r["file"], cat=r["cat"]))[r["kind"]] = dict(query=r["query"], verdict=r["verdict"], z=r["z"])
        listen["match"] = dict(rate=rate, n=len(rows) // 3, clips=list(clips.values()))
    if "rank" in res:
        rows = res["rank"]
        listen["rank"] = dict(top1=round(sum(r["pos"] == 0 for r in rows) / len(rows), 3), n=len(rows),
                              misses=[r for r in rows if r["pos"] != 0])
    if "find" in res:
        rows = res["find"]
        listen["find"] = dict(top1=round(sum(bool(r["hits"]) and r["hits"][0]["kind"] == "target" for r in rows) / len(rows), 3),
                              top3=round(sum(sum(h["kind"] == "target" for h in r["hits"]) for r in rows) / (3 * len(rows)), 3),
                              n=len(rows), cases=rows)
    if "realness" in res:
        rows = res["realness"]
        ok = [(r["p_real"] >= 0.5) == (r["truth"] == "real") for r in rows if r["p_real"] is not None]
        listen["realness"] = dict(acc=round(sum(ok) / len(ok), 3), n=len(ok),
                                  real_ok=round(sum(r["p_real"] >= 0.5 for r in rows if r["truth"] == "real") / max(1, sum(r["truth"] == "real" for r in rows)), 3),
                                  made_ok=round(sum(r["p_real"] < 0.5 for r in rows if r["truth"] == "made") / max(1, sum(r["truth"] == "made" for r in rows)), 3),
                                  rows=rows)
    if "describe" in res:
        listen["describe"] = res["describe"]
    # AI 替 tobe 挑素材（configs/sound/pick.yaml，pick_eval.py）；picked 是 tobe 听完选的，和 earshot 排第一的对照
    pick = []
    pick_path = ROOT / "data/outputs/sound/pick/results.json"
    if pick_path.is_file():
        picked = yaml.safe_load((ROOT / "configs/sound/pick.yaml").read_text()).get("picked") or {}
        pick = [dict(r, tobe=picked.get(r["animal"])) for r in json.loads(pick_path.read_text())]
    return dict(make=make, listen=listen, pick=pick)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, build in [("stt", stt), ("stt-size", stt_size), ("media", media), ("vad", vad), ("tidy", tidy), ("tts-eval", tts_eval), ("tts-ref-length", tts_ref_length), ("tts-gsv", tts_gsv), ("tts-scene", tts_scene), ("sound", sound)]:
        try:
            data = build()
        except (FileNotFoundError, KeyError, json.JSONDecodeError) as error:
            print(f"跳过 {name}：{error}")
            continue
        (OUT / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False))
        print(f"写出 {name}.json")


if __name__ == "__main__":
    main()
