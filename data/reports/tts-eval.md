# 本机 TTS 横评（MLX）

2026-11-18 · Apple M4 Max / 64 GB · mlx-audio 0.6.3 · 物料 [configs/tts/cases.yaml](../../configs/tts/cases.yaml)

## 结论

- **日常克隆用 Qwen3-TTS 1.7B（MLX 8bit）**：总错误率最低（3.5%），数字、多音字、中英夹杂、两百字长段落都读对，RTF 0.24（比实时快 4 倍），加载 3 秒。以前只能用 CPU float32 跑、mps 会出 nan，换成 MLX 后这个问题没了
- **VoxCPM2 最像参考声音**（相似度 0.82），普通句子 0 错，但连续重复词会多说少说（16% 错），多音字那句吞了「行长」，「200ms」读乱
- **OmniVoice 不适合长文本**：普通句子 0 错，但两百字一口气生成时漏了一大段、结尾乱了；数字也有吞字；RTF 约 0.94，三者里最慢
- **声音设计**：三家都能按描述出声，转回文字基本全对，哪个更贴描述要听
- 这些都只是「说没说对」和「像不像」的机器指标，**还没人工听过**；自然度、情绪、停顿要在看板上听

## 结果

错误率：生成的语音转回文字和原文比（中文 Paraformer-zh 算 CER，英文和中英夹杂用本机 stt），越低越好。像：CAM++ 说话人相似度，和参考录音比，0.8 以上算像

| 模型 | 普通句子 | 绕口令 | 重复词 | 日常写法 | 长段落 | 声音设计 | RTF | 加载 | 内存峰值 |
|---|---|---|---|---|---|---|---:|---:|---:|
| Qwen3-TTS 1.7B 8bit | 2.4% · 0.78 | 3.5% · 0.78 | 6.9% · 0.82 | 3.2% · 0.81 | **1.2%** · 0.82 | 1.0%（VoiceDesign 版） | **0.24** | 3 秒 | 10.9 GB |
| OmniVoice bf16 | **0.0%** · 0.81 | 4.2% · 0.83 | **4.6%** · 0.82 | 7.9% · 0.78 | 14.9% · 0.71 | 0.0% | 0.94 | 5 秒 | **4.2 GB** |
| VoxCPM2 8bit | **0.0%** · **0.83** | 4.9% · 0.80 | 16.2% · 0.81 | 7.9% · 0.82 | 2.5% · 0.78 | 0.0% | 0.72 | 2 秒 | 9.9 GB |

- 日常写法里 Qwen3-TTS 的 4 个错全是「200ms」读成「200 毫秒」，按期望算对
- 普通句子 8 条、绕口令 4 条、重复词 3 条来自 Seed-TTS-Eval 中文集抽样（各带公开参考录音）；日常写法 5 条和长段落 1 条用 tobe 自己的录音当参考
- 每条只生成一次，样本少，差一两个字不说明谁更好；Seed-TTS-Eval 官方全量数字和这里不可比

## 没测的

- **IndexTTS 2.5**：MLX 版要另装 `vanch007/mlx-indextts2`（权重 `vanch007/mlx-indextts2-2.5-8bit` 已下载），装依赖时被自动权限拦下，等 tobe 决定
- CosyVoice3：只有 CPU / CUDA 版，之前在 CPU 上测过能力样例，没进这轮横评
- 情绪控制、流式输出、停顿和笑声这类标记

## 复现

```bash
scripts/research/tts/download.sh   # 下载固定 revision 的权重，见脚本里的列表
HF_HUB_OFFLINE=1 .temp/playground/mlx-stt/.venv/bin/python scripts/research/tts/mlx_run.py qwen3   # 还有 qwen3-design、omnivoice、voxcpm2
PYTHONPATH=src:scripts .venv/bin/python scripts/research/tts/score.py
```

Seed-TTS-Eval 的清单和参考录音从 HF 镜像 `wanghappy/seedtts-eval` 的 `zh/` 下载到 `data/input/tts-eval/seed-tts-eval/`；生成的语音在 `data/outputs/tts-eval/`，都不进 Git
