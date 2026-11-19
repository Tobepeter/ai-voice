"""参考录音录多长：同一个人、同样 5 句话，参考取 3 / 6 / 10 / 20 / 40 秒，比像不像、说没说对

做法照格罗宁根大学那篇硕士论文（XTTS-v2，1–40 秒六档）：长的参考在句子边界把几句拼起来；
相似度不和参考本身比（参考越长肯定越像自己），和这个人没进参考的另外 10 句比

物料：AISHELL-3（HF shenyunhang/AISHELL-3@e1af0fa，录音棚普通话，一人四五百句）两位北方说话人，
女声 SSB0005、男声 SSB0273，各取前 30 句：第 1–20 句拼参考，第 21–30 句拼成对照录音
要说的 5 句取 configs/tts/cases.yaml 普通句子组的前 5 句

先下载两位说话人按文件名排序的前 30 句（hf_hub_download，编号不连续），再在主环境运行：
  HF_HUB_OFFLINE=1 .venv/bin/python scripts/research/tts/ref_length.py
输出 data/input/tts-eval/ref-length/<说话人>/（不进 Git）和 configs/tts/ref-length.yaml（格式同 cases.yaml）
之后：TTS_CASES=configs/tts/ref-length.yaml TTS_OUT=data/outputs/tts-ref-length 跑 mlx_run.py 和 score.py
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml
from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parents[3]
REPO, REV = "shenyunhang/AISHELL-3", "e1af0fa23933585f1844b3c07b71006f86589bab"
SPEAKERS = {"SSB0005": "女声", "SSB0273": "男声"}
LENGTHS = [3, 6, 10, 20, 40]
OUT = ROOT / "data/input/tts-eval/ref-length"
GAP = 0.2  # 句子之间补的静音秒数


def transcripts():
    """content.txt 一行是「文件名 字 拼音 字 拼音 …」，只留汉字"""
    path = hf_hub_download(REPO, "train/content.txt", repo_type="dataset", revision=REV)
    table = {}
    for line in Path(path).read_text().splitlines():
        name, *rest = line.split()
        table[name.removesuffix(".wav")] = "".join(token for token in rest if re.fullmatch(r"[一-鿿]+", token))
    return table


def clips(speaker, text):
    """编号不连续，按文件名排序取前 30 句；要先下载（见文件头），这里只读缓存"""
    folder = Path(hf_hub_download(REPO, "train/content.txt", repo_type="dataset", revision=REV)).parent / "wav" / speaker
    items = []
    for path in sorted(folder.glob("*.wav"))[:30]:
        audio, rate = sf.read(path)
        items.append(dict(name=path.stem, audio=audio, rate=rate, text=text[path.stem]))
    assert len(items) == 30, f"{speaker} 只有 {len(items)} 句，先下载前 30 句"
    return items


def join(items):
    rate = items[0]["rate"]
    gap = np.zeros(int(GAP * rate))
    return np.concatenate([part for item in items for part in (item["audio"], gap)][:-1]), rate


def prompt(items, seconds):
    """在前 20 句里找连续的几句，拼起来总长最接近目标秒数（第一句就有 9 秒多，不能只从头往后拼）"""
    def length(part):
        return sum(len(item["audio"]) / item["rate"] for item in part) + GAP * (len(part) - 1)

    windows = [items[i:j] for i in range(len(items)) for j in range(i + 1, len(items) + 1)]
    return min(windows, key=lambda part: (abs(length(part) - seconds), len(part)))


def main():
    text = transcripts()
    targets = yaml.safe_load((ROOT / "configs/tts/cases.yaml").read_text())["groups"][0]["cases"][:5]
    groups = []
    for speaker, label in SPEAKERS.items():
        items = clips(speaker, text)
        folder = OUT / speaker
        folder.mkdir(parents=True, exist_ok=True)
        audio, rate = join(items[20:])
        compare = folder / "compare.wav"
        sf.write(compare, audio, rate)
        for seconds in LENGTHS:
            picked = prompt(items[:20], seconds)
            audio, rate = join(picked)
            path = folder / f"ref{seconds}s.wav"
            sf.write(path, audio, rate)
            groups.append(dict(
                key=f"{speaker}-{seconds}s", name=f"{label} {seconds} 秒", speaker=speaker, seconds=seconds,
                actual=round(len(audio) / rate, 1), sentences=len(picked),
                prompt=str(path.relative_to(ROOT)), prompt_text="，".join(item["text"] for item in picked) + "。",
                compare=str(compare.relative_to(ROOT)),
                cases=[dict(id=f"t{index + 1}", text=case["text"]) for index, case in enumerate(targets)]))
            print(speaker, seconds, "秒 → 实际", groups[-1]["actual"], "秒，", len(picked), "句")
    header = (
        "# 参考录音录多长：scripts/research/tts/ref_length.py 生成，别手改\n"
        "# AISHELL-3 两位说话人（女声 SSB0005、男声 SSB0273），参考取 3 / 6 / 10 / 20 / 40 秒，同样 5 句话；\n"
        "# 期望：越长越像，过了 10–20 秒基本不再涨（论文结论）；字不该因为参考变长而读错\n"
        "# 相似度和 compare（这个人没进参考的第 21–30 句）比，不和参考本身比\n\n")
    (ROOT / "configs/tts/ref-length.yaml").write_text(header + yaml.safe_dump(dict(groups=groups), allow_unicode=True, sort_keys=False, width=200))


if __name__ == "__main__":
    main()
