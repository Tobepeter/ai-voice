# 外部源码与环境

`external/` 的实际 checkout、环境、权重和生成文件不由外层 Git 管理；不要把它们直接 `git add` 成未配置的嵌套仓库。此文件记录已有来源，未改成 Git submodule，也不移动现有内容

2026-12-23 起，CosyVoice2 / 3、Qwen3-TTS 原版、IndexTTS 2.5（含 w2v-bert-2.0）、GPT-SoVITS 的权重已从全局缓存删除，本目录下的源码和环境也全部删除，只留这份说明；下面是当时的版本和安装步骤，要重跑 `scripts/` 里对应的脚本，得先按它重建并重新下载权重

## CosyVoice

2026-10-30 本地核对：

- 源码：<https://github.com/FunAudioLLM/CosyVoice.git>
- 提交：`ace7c47f41bbd303aa6bf1ea80e6f9fbd595cd40`
- `third_party/Matcha-TTS` 子模块：`dd9105b34bf2be2230f4aa1e4769fb586a3c824e`

在新 checkout 手动恢复源码：

```bash
git clone https://github.com/FunAudioLLM/CosyVoice.git external/CosyVoice
git -C external/CosyVoice checkout ace7c47f41bbd303aa6bf1ea80e6f9fbd595cd40
git -C external/CosyVoice submodule update --init --recursive
```

Python 环境和权重另行准备，已有实验入口见 [声线报告](../data/reports/voice-cloning/README.md) 和 [脚本说明](../scripts/README.md)。源码提交不等于权重版本，也不代表已经完整锁定 TTS 环境

## Qwen3-TTS

`external/qwen3-tts/` 当前仅存放独立 `.venv`，不是独立源码仓库。不要把在该目录执行 `git rev-parse` 得到的外层工程提交当成 Qwen3-TTS 的版本

直接依赖约定见 [scripts/README.md](../scripts/README.md)，已有结果见 [VoiceDesign 报告](../data/reports/voice-cloning/qwen3-tts-voice-design.md)

## mlx-indextts2（IndexTTS 2.5 的 MLX 版）

2026-11-18 克隆，给 TTS 横评用（见 `data/reports/tts-eval.md`）。环境在 `external/mlx-indextts2/.venv`（1.2 GB，torch 2.10.0、mlx 0.31.1）。PyPI 在本机只有约 20 KB/s，按锁文件导出带哈希的清单后从清华镜像装，哈希对不上会拒装：

```bash
cd external/mlx-indextts2
uv export --extra v25 --format requirements-txt --no-emit-project --frozen -o /tmp/indextts-requirements.txt
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python --require-hashes --index-url https://pypi.tuna.tsinghua.edu.cn/simple -r /tmp/indextts-requirements.txt
uv pip install --python .venv/bin/python --no-deps -e .
```

运行时还要两个辅助模型，下到 HF 全局缓存：`facebook/w2v-bert-2.0`（`da985ba0987f70aaeb84a80f2851cfac8c697a7b`，只要 config.json、preprocessor_config.json、model.safetensors；要有 refs/main，不能只按提交号下）和 `funasr/campplus`（`e4b6ede7ce16997aff4ae69fbca1f0175e2afede`）。另测了 fp16 权重 HF `mlx-community/IndexTTS-2.5-fp16`（`65644cd70d`）

- 源码：<https://github.com/vanch007/mlx-indextts2>（MIT）
- 提交：`a7666367b8551656a2029ad75f259cb5e4936b3b`
- 权重：HF `vanch007/mlx-indextts2-2.5-8bit`，`3170ceff8032ab6d0c2945e72068a03ea8c68461`；模型许可是 B 站的模型使用协议，不是开源许可

```bash
git clone https://github.com/vanch007/mlx-indextts2.git external/mlx-indextts2
git -C external/mlx-indextts2 checkout a7666367b8551656a2029ad75f259cb5e4936b3b
```

## GPT-SoVITS（训练专属声线）

- 源码：`external/GPT-SoVITS`，RVC-Boss/GPT-SoVITS@6d51ffceafbf240145619af4c92408a6e54b7924（2026-11-11）。GitHub 这边 git clone 只有十几 KB/s，用 `https://codeload.github.com/RVC-Boss/GPT-SoVITS/tar.gz/<提交号>` 下源码包解压（不支持续传，断了要重下）
- 环境：`external/gsv-env/.venv`，`uv venv --python 3.11`，PyTorch 2.7.0（官方在 Apple 芯片上测过的版本）；依赖照 `install.sh` 的顺序装：`uv pip install --no-deps -r extra-req.txt`，再 `uv pip install -r requirements.txt torch==2.7.0 torchaudio==2.7.0`，都走清华镜像（`UV_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple`）
- 补的坑：
  - `requirements.txt` 只写了 `gradio<5`，会装成 3.36.1 配上新的 gradio_client，导入就报错；改装 `gradio==4.44.1`
  - 推理要 `resampy`，requirements 里没写，要补装
  - `split_lang` 写死用 fast_langdetect 的完整版语种模型（126 MB，从 Facebook 官网下，这边很慢）；`gsv_infer.py` 里把它换成包里自带的精简版，纯中文够用
  - webui 启动时会往 site-packages 写 `users.pth` 加路径、会建 `SoVITS_weights_*` / `GPT_weights_*` 目录；命令行跑这两件事都要自己做，`gsv_train.py` 里用 PYTHONPATH 和 mkdir 补上
- 权重（v2ProPlus）：HF `lj1995/GPT-SoVITS@8f88575` 的 chinese-hubert-base、chinese-roberta-wwm-ext-large、s1v3.ckpt、v2Pro/s2{G,D}v2ProPlus.pth、sv/pretrained_eres2netv2w24s4ep4.ckpt，G2PW 取自 HF Space `lj1995/GPT-SoVITS-ProPlus@ff04190` 的 text/G2PWModel；都在 HF 全局缓存，`GPT_SoVITS/pretrained_models/` 和 `GPT_SoVITS/text/G2PWModel` 是指过去的软链接
- 训练和推理：`scripts/research/tts/gsv_train.py`（准备数据 → 提特征 → SoVITS 8 轮 → 导出 → GPT 15 轮，参数照 webui 默认，Mac 只用 CPU）、`scripts/research/tts/gsv_infer.py [gsv-zero | gsv-1min]`
