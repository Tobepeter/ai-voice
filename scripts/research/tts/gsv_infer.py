"""GPT-SoVITS 推理：零样本（官方预训练权重）和 1 分钟微调后，各读同样 5 句，和前面几个模型放在一起比

参考录音、要读的话、对照录音都取 configs/tts/ref-length.yaml 的 SSB0005-10s 组（女声 10 秒参考），
所以分数能直接和 Qwen3-TTS、VoxCPM2、OmniVoice 在 10 秒那档比

运行（在工程根目录）：external/gsv-env/.venv/bin/python scripts/research/tts/gsv_infer.py [gsv-zero | gsv-1min]
输出 data/outputs/tts-gsv/<变体>/SSB0005-10s/<id>.wav 和 runs.jsonl；打分：
  TTS_CASES=configs/tts/ref-length.yaml TTS_OUT=data/outputs/tts-gsv PYTHONPATH=src:scripts .venv/bin/python scripts/research/tts/score.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import soundfile as sf
import yaml

ROOT = Path(__file__).resolve().parents[3]
GSV = ROOT / "external/GPT-SoVITS"
OUT = ROOT / "data/outputs/tts-gsv"
GROUP = "SSB0005-10s"
EXP = "SSB0005-1min"


def weights(name):
    if name == "gsv-zero":
        return "GPT_SoVITS/pretrained_models/s1v3.ckpt", "GPT_SoVITS/pretrained_models/v2Pro/s2Gv2ProPlus.pth"
    gpt = sorted((GSV / "GPT_weights_v2ProPlus").glob(f"{EXP}-e*.ckpt"), key=lambda p: int(p.stem.split("-e")[-1]))[-1]
    sovits = sorted((GSV / "SoVITS_weights_v2ProPlus").glob(f"{EXP}_e*_s*.pth"), key=lambda p: int(p.stem.split("_e")[1].split("_")[0]))[-1]
    return str(gpt.relative_to(GSV)), str(sovits.relative_to(GSV))


def main(name="gsv-1min"):
    os.chdir(GSV)
    sys.path[:0] = [str(GSV), str(GSV / "GPT_SoVITS")]
    # split_lang 好几处写死用 fast_langdetect 的完整版模型（126 MB，要从 Facebook 官网下，这边很慢）；
    # 读的都是纯中文，统一换成它自带的精简版就够分辨，不改它们的源码
    import fast_langdetect
    detect = fast_langdetect.detect
    fast_langdetect.detect = lambda text, *args, model=None, **kwargs: detect(text, *args, model="lite", **kwargs)
    from TTS_infer_pack.TTS import TTS, TTS_Config

    gpt, sovits = weights(name)
    group = next(g for g in yaml.safe_load((ROOT / "configs/tts/ref-length.yaml").read_text())["groups"] if g["key"] == GROUP)
    started = time.perf_counter()
    tts = TTS(TTS_Config({"custom": dict(device="cpu", is_half=False, version="v2ProPlus", t2s_weights_path=gpt, vits_weights_path=sovits,
                                         bert_base_path="GPT_SoVITS/pretrained_models/chinese-roberta-wwm-ext-large",
                                         cnhuhbert_base_path="GPT_SoVITS/pretrained_models/chinese-hubert-base")}))
    load_seconds = time.perf_counter() - started
    folder = OUT / name / GROUP
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for case in group["cases"]:
        began = time.perf_counter()
        rate, audio = next(tts.run(dict(text=case["text"], text_lang="all_zh", ref_audio_path=str(ROOT / group["prompt"]), prompt_text=group["prompt_text"],
                                        prompt_lang="all_zh", seed=42, text_split_method="cut1")))
        seconds = time.perf_counter() - began
        target = folder / f"{case['id']}.wav"
        sf.write(target, audio, rate)
        duration = len(audio) / rate
        rows.append(dict(model=name, gpt=gpt, sovits=sovits, group=GROUP, id=case["id"], audio=str(target.relative_to(ROOT)),
                         seconds=round(seconds, 3), audio_seconds=round(duration, 3), sample_rate=rate,
                         rtf=round(seconds / max(duration, 1e-6), 3), load_seconds=round(load_seconds, 2)))
        print(case["id"], rows[-1]["rtf"], flush=True)
    (OUT / name / "runs.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


if __name__ == "__main__":
    main(*sys.argv[1:])
