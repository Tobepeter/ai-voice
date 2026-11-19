"""从 CV3-Eval 抽样：参考录音存成 wav，打印 configs/tts/cases.yaml 用的分组

CV3-Eval 是 CosyVoice3 团队发布的零样本合成评测集（https://github.com/FunAudioLLM/CV3-Eval），参考录音取自
Common Voice、FLEURS、EmoBox 和网上的真实录音，不是录音棚的干净声音。这里只取和中文有关的 4 个子集，
parquet 下载自 HF yuekai/CV3-Eval@6ea9d36 到 data/input/tts-eval/cv3-eval/data/（不进 Git）

主环境运行：.venv/bin/python scripts/research/tts/cv3_sample.py
"""
from __future__ import annotations

import io
import random
import re
from pathlib import Path

import pyarrow.parquet as pq
import soundfile as sf

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "data/input/tts-eval/cv3-eval"
SEED = 20261119
CANTONESE = r"[唔啱嘅咗系冇乜佢哋嘢]"


def rows(split):
    return pq.read_table(BASE / f"data/{split}-00000-of-00001.parquet").to_pylist()


def pick():
    rng = random.Random(SEED)
    groups = {}
    groups["cv3-wild"] = rng.sample(rows("zero_shot_zh"), 10)
    # 难例里有粤语句子，用普通话识别打分不公平，去掉
    groups["cv3-hard"] = rng.sample([r for r in rows("zero_shot_hard_zh") if not re.search(CANTONESE, r["target_text"])], 5)
    emotion = rows("emotion_zeroshot_zh")
    groups["cv3-emotion"] = [r for kind in ("happy_high", "sad_high", "angry_high")
                             for r in rng.sample([r for r in emotion if f"_{kind}_" in r["id"]], 2)]
    # 只要中文参考：有汉字、没有假名（日文也有汉字）
    cross = [r for r in rows("cross_lingual_zeroshot_to_en")
             if re.search(r"[一-鿿]", r["prompt_text"]) and not re.search(r"[ぁ-ヿ]", r["prompt_text"])]
    groups["cv3-cross-en"] = rng.sample(cross, 6)
    return groups


def main():
    for key, picked in pick().items():
        print(f"# {key}")
        for r in picked:
            target = BASE / "wavs" / key / f"{r['id']}.wav"
            target.parent.mkdir(parents=True, exist_ok=True)
            audio, rate = sf.read(io.BytesIO(r["prompt_audio"]["bytes"]))
            sf.write(target, audio, rate)
            text = clean(r["target_text"])
            prompt_text = r["prompt_text"].strip()
            print(f"      - {{id: {r['id']}, prompt: {target.relative_to(ROOT)}, prompt_text: {yaml_str(prompt_text)}, "
                  f"text: {yaml_str(text)}}}  # 参考 {len(audio) / rate:.1f} 秒")


def clean(text):
    """英文目标里有 CSV 转义留下的成对引号（\"\"x\"\"），还原成普通引号"""
    text = text.strip().replace("\n", " ")
    if text.startswith('"') and text.endswith('"') and '""' in text:
        text = text[1:-1].replace('""', '"')
    return text


def yaml_str(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


if __name__ == "__main__":
    main()
