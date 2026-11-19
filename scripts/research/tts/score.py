"""TTS 横评打分：把生成的语音转回文字算错误率，再和参考录音比说话人相似度

主环境运行：PYTHONPATH=src:scripts .venv/bin/python scripts/research/tts/score.py [模型 ...]
不写模型名时打分 data/outputs/tts-eval/ 下全部模型，结果写回各模型目录的 scores.jsonl，汇总打印

- 错误率：中文用 Paraformer-zh 转写算 CER（Seed-TTS-Eval 中文的做法）；英文和中英夹杂 Paraformer 认不好，
  改用本机 stt（Qwen3-ASR）算 WER / MER。计分前的规范化和 STT 固定集一样（fair_stt_report.tokens）
- 相似度：CAM++（魔搭 iic/speech_campplus_sv_zh-cn_16k-common）提取说话人特征，算和参考录音的余弦相似度；
  声音设计没有参考录音，不算
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

import re

from ai_voice.stt.engines.funasr_models import load_model
from fair_stt_report import edit_distance, tokens

ROOT = Path(__file__).resolve().parents[3]
CASES = ROOT / os.environ.get("TTS_CASES", "configs/tts/cases.yaml")  # 和 mlx_run.py 一样可以换物料
OUT = ROOT / os.environ.get("TTS_OUT", "data/outputs/tts-eval")
CAMPP = Path.home() / ".cache/modelscope/hub/models/iic/speech_campplus_sv_zh-cn_16k-common"
# 中英夹杂、英文用 stt；其余用 Paraformer。组或用例里写了 metric 的按它来（跨语种组是 en）
METRIC = {"mixed": "mixed", "en": "en"}


def conf():
    data = yaml.safe_load(CASES.read_text())
    root = ROOT / data.get("seed_root", ".")
    index = {}
    for group in data["groups"]:
        for case in group["cases"]:
            prompt = case.get("prompt") or group.get("prompt")
            if prompt:
                prompt = root / prompt if prompt.startswith("prompt-wavs/") else ROOT / prompt
            # 相似度默认和参考录音比；写了 compare 的和它比（参考录音录多长那组：和没进参考的录音比）
            compare = case.get("compare") or group.get("compare")
            index[(group["key"], case["id"])] = dict(text=case["text"], prompt=ROOT / compare if compare else prompt,
                                                     metric=case.get("metric") or group.get("metric"))
    return index


def to16k(path, folder, tag):
    """生成的和参考录音可能同名（CV3-Eval 两边都用 id），临时文件按 tag 分开，不然会互相覆盖"""
    target = Path(folder) / f"{tag}-{Path(path).stem}.16k.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-ar", "16000", "-ac", "1", str(target)], check=True)
    return target


def hear(paraformer, path):
    """直接调 Paraformer，不走适配器的 30 秒限制（长段落一条约一分钟）"""
    text = paraformer.generate(input=str(path), batch_size=1)[0].get("text", "")
    return re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)


def stt(path):
    result = subprocess.run(["stt", "transcribe", str(path), "--json"], capture_output=True, text=True, timeout=300)
    return json.loads(result.stdout)["text"] if result.returncode == 0 else ""


def main(names):
    import torch
    from funasr import AutoModel

    index = conf()
    paraformer = load_model("paraformer-zh", local_only=True)
    speaker = AutoModel(model=str(CAMPP), disable_update=True, disable_pbar=True, disable_log=True)
    cache = {}

    def embed(path):
        if path not in cache:
            cache[path] = speaker.generate(input=str(path))[0]["spk_embedding"]
        return cache[path]

    names = names or sorted(p.name for p in OUT.iterdir() if (p / "runs.jsonl").is_file())
    for name in names:
        rows = [json.loads(line) for line in (OUT / name / "runs.jsonl").read_text().splitlines() if line.strip()]
        scored = []
        with tempfile.TemporaryDirectory() as folder:
            for row in rows:
                if "error" in row:
                    scored.append(row)
                    continue
                case = index[(row["group"], row["id"])]
                wav = to16k(ROOT / row["audio"], folder, f"gen-{row['group']}")
                metric = case["metric"] or METRIC.get(row["id"], "zh")
                heard = stt(wav) if metric != "zh" else hear(paraformer, wav)
                reference = tokens(case["text"], metric)
                errors = edit_distance(reference, tokens(heard, metric))
                similarity = None
                if case["prompt"]:
                    prompt = to16k(case["prompt"], folder, f"ref-{row['group']}")
                    similarity = float(torch.nn.functional.cosine_similarity(embed(wav), embed(prompt))[0])
                scored.append(dict(row, heard=heard, metric=metric, errors=errors, total=len(reference),
                                   similarity=None if similarity is None else round(similarity, 3)))
        (OUT / name / "scores.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in scored))
        summary(name, scored)


def summary(name, rows):
    ok = [r for r in rows if "error" not in r]
    print(f"== {name}：{len(ok)}/{len(rows)} 条成功")
    for group in dict.fromkeys(r["group"] for r in ok):
        part = [r for r in ok if r["group"] == group]
        errors, total = sum(r["errors"] for r in part), sum(r["total"] for r in part)
        sims = [r["similarity"] for r in part if r["similarity"] is not None]
        rtf = sum(r["seconds"] for r in part) / sum(r["audio_seconds"] for r in part)
        print(f"  {group:12s} 错误率 {errors}/{total} = {errors / max(total, 1):.1%}  "
              f"相似度 {sum(sims) / len(sims):.3f}" if sims else f"  {group:12s} 错误率 {errors}/{total} = {errors / max(total, 1):.1%}  ",
              f" RTF {rtf:.2f}")


if __name__ == "__main__":
    main(sys.argv[1:])
