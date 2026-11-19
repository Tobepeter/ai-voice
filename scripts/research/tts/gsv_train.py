"""训练专属声线：GPT-SoVITS v2ProPlus 用 1 分钟录音微调，把 webui 里点的五步按顺序用命令行跑

源码在 external/GPT-SoVITS（RVC-Boss/GPT-SoVITS@6d51ffc），环境在 external/gsv-env，权重链接到 HF 全局缓存，见 external/README.md
物料：AISHELL-3 女声 SSB0005 按文件名排序的前 13 句（共 63 秒，和「参考录音录多长」那组同一批），第 21–30 句留作对照不参与训练
参数照 webui 默认：Mac 只能用 CPU 训练（官方说 Mac GPU 训出来质量明显差），所以不开半精度，批大小按内存折半为 8；
SoVITS 8 轮、GPT 15 轮

运行（在工程根目录）：external/gsv-env/.venv/bin/python scripts/research/tts/gsv_train.py
产物：GPT-SoVITS 目录下 logs/<实验名>/（中间特征）、SoVITS_weights_v2ProPlus/、GPT_weights_v2ProPlus/（训好的权重）
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
GSV = ROOT / "external/GPT-SoVITS"
EXP = "SSB0005-1min"
CLIPS = 13
VERSION = "v2ProPlus"
DATA = ROOT / "data/input/tts-eval/gsv" / EXP


def prepare():
    """拷出训练用的句子，写 GPT-SoVITS 的标注清单：文件名|说话人|语言|文字"""
    sys.path.insert(0, str(ROOT / "scripts/research/tts"))
    import ref_length

    os.environ["HF_HUB_OFFLINE"] = "1"
    items = ref_length.clips("SSB0005", ref_length.transcripts())[:CLIPS]
    wavs = DATA / "wavs"
    wavs.mkdir(parents=True, exist_ok=True)
    lines = []
    for item in items:
        import soundfile as sf
        sf.write(wavs / f"{item['name']}.wav", item["audio"], item["rate"])
        lines.append(f"{item['name']}.wav|SSB0005|zh|{item['text']}")
    (DATA / "train.list").write_text("\n".join(lines) + "\n")
    seconds = sum(len(item["audio"]) / item["rate"] for item in items)
    print(f"训练数据 {len(items)} 句，{seconds:.0f} 秒")


def run(script, **env):
    started = time.perf_counter()
    base = dict(os.environ, version=VERSION, is_half="False", exp_name=EXP, opt_dir=f"logs/{EXP}", i_part="0", all_parts="1",
                _CUDA_VISIBLE_DEVICES="0", inp_text=str(DATA / "train.list"), inp_wav_dir=str(DATA / "wavs"))
    base.update({key: str(value) for key, value in env.items()})
    # webui 启动时往 site-packages 写 users.pth 加这些路径；命令行跑没有，用 PYTHONPATH 补上，不改环境
    base["PYTHONPATH"] = ":".join(str(GSV / sub) for sub in ("", "GPT_SoVITS/BigVGAN", "tools", "tools/asr", "GPT_SoVITS", "tools/uvr5"))
    subprocess.run([sys.executable, "-s", script, *base.pop("args", "").split()], cwd=GSV, env=base, check=True)
    print(f"== {script}：{time.perf_counter() - started:.0f} 秒", flush=True)


def features():
    opt = GSV / "logs" / EXP
    opt.mkdir(parents=True, exist_ok=True)
    run("GPT_SoVITS/prepare_datasets/1-get-text.py", bert_pretrained_dir="GPT_SoVITS/pretrained_models/chinese-roberta-wwm-ext-large")
    (opt / "2-name2text-0.txt").rename(opt / "2-name2text.txt")
    run("GPT_SoVITS/prepare_datasets/2-get-hubert-wav32k.py", cnhubert_base_dir="GPT_SoVITS/pretrained_models/chinese-hubert-base")
    run("GPT_SoVITS/prepare_datasets/2-get-sv.py", sv_path="GPT_SoVITS/pretrained_models/sv/pretrained_eres2netv2w24s4ep4.ckpt")
    run("GPT_SoVITS/prepare_datasets/3-get-semantic.py", pretrained_s2G=f"GPT_SoVITS/pretrained_models/v2Pro/s2G{VERSION}.pth",
        s2config_path=f"GPT_SoVITS/configs/s2{VERSION}.json")
    part = opt / "6-name2semantic-0.tsv"
    (opt / "6-name2semantic.tsv").write_text("item_name\tsemantic_audio\n" + part.read_text().strip("\n") + "\n")
    part.unlink()


def train_sovits():
    """照 webui 的 open1Ba 填配置"""
    data = json.loads((GSV / f"GPT_SoVITS/configs/s2{VERSION}.json").read_text())
    data["train"].update(fp16_run=False, batch_size=8, epochs=8, text_low_lr_rate=0.4,
                         pretrained_s2G=f"GPT_SoVITS/pretrained_models/v2Pro/s2G{VERSION}.pth",
                         pretrained_s2D=f"GPT_SoVITS/pretrained_models/v2Pro/s2D{VERSION}.pth",
                         if_save_latest=True, if_save_every_weights=True, save_every_epoch=4, gpu_numbers="0", grad_ckpt=False, lora_rank=32)
    data["model"]["version"] = VERSION
    data["data"]["exp_dir"] = data["s2_ckpt_dir"] = f"logs/{EXP}"
    data.update(save_weight_dir=f"SoVITS_weights_{VERSION}", name=EXP, version=VERSION)
    (GSV / f"logs/{EXP}/logs_s2_{VERSION}").mkdir(parents=True, exist_ok=True)
    config = GSV / "TEMP/tmp_s2.json"
    config.parent.mkdir(exist_ok=True)
    config.write_text(json.dumps(data))
    run("GPT_SoVITS/s2_train.py", args=f"--config {config}")


EXPORT = """
import sys, torch, utils
from process_ckpt import savee
hps = utils.get_hparams_from_file(sys.argv[1])
state = torch.load(sys.argv[2], map_location="cpu")
ckpt = {key.removeprefix("module."): value for key, value in state["model"].items()}
print(savee(ckpt, sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), hps, model_version=hps.model.version))
"""


def export_sovits():
    """训练结束时导出推理用的小权重；目录不存在时 s2_train 会导出失败，但完整存档还在 logs/ 里，从那里补导出"""
    (GSV / f"SoVITS_weights_{VERSION}").mkdir(exist_ok=True)
    data = json.loads((GSV / "TEMP/tmp_s2.json").read_text())
    epochs = data["train"]["epochs"]
    steps = epochs * -(-CLIPS // data["train"]["batch_size"]) * 6  # 只用来起文件名，和 s2_train 的 _e{轮}_s{步} 对齐
    run_code(EXPORT, "TEMP/tmp_s2.json", f"logs/{EXP}/logs_s2_{VERSION}/G_233333333333.pth", f"{EXP}_e{epochs}_s{steps}", epochs, steps)


def run_code(code, *args):
    env = dict(os.environ, PYTHONPATH=":".join(str(GSV / sub) for sub in ("", "GPT_SoVITS", "tools")))
    subprocess.run([sys.executable, "-s", "-c", code, *map(str, args)], cwd=GSV, env=env, check=True)


def train_gpt():
    """照 webui 的 open1Bb 填配置"""
    data = yaml.safe_load((GSV / "GPT_SoVITS/configs/s1longer-v2.yaml").read_text())
    data["train"].update(precision="32", batch_size=8, epochs=15, save_every_n_epoch=5, if_save_every_weights=True,
                         if_save_latest=True, if_dpo=False, half_weights_save_dir=f"GPT_weights_{VERSION}", exp_name=EXP)
    data.update(pretrained_s1="GPT_SoVITS/pretrained_models/s1v3.ckpt", train_semantic_path=f"logs/{EXP}/6-name2semantic.tsv",
                train_phoneme_path=f"logs/{EXP}/2-name2text.txt", output_dir=f"logs/{EXP}/logs_s1_{VERSION}")
    (GSV / f"logs/{EXP}/logs_s1").mkdir(parents=True, exist_ok=True)
    config = GSV / "TEMP/tmp_s1.yaml"
    config.write_text(yaml.dump(data, default_flow_style=False))
    run("GPT_SoVITS/s1_train.py", args=f"--config_file {config}", hz="25hz")


def main(*steps):
    steps = steps or ("prepare", "features", "sovits", "gpt")
    if "prepare" in steps:
        prepare()
    if "features" in steps:
        shutil.rmtree(GSV / "logs" / EXP, ignore_errors=True)
        features()
    # webui 启动时会建这两个权重目录，命令行跑要自己建，不然训完导出会失败
    for folder in (f"SoVITS_weights_{VERSION}", f"GPT_weights_{VERSION}"):
        (GSV / folder).mkdir(exist_ok=True)
    if "sovits" in steps:
        train_sovits()
    if "export" in steps:
        export_sovits()
    if "gpt" in steps:
        train_gpt()


if __name__ == "__main__":
    main(*sys.argv[1:])
