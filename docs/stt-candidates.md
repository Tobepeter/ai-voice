# STT 候选当前状态

更新：2026-12-31。先看 [当前选型](./stt-research.md)；下表区分已有实测与尚未实测，不把历史阶段的未完成项重复列为新待办

## 已测与处置

| 方向 | 实际完成 | 当前处置 |
|---|---|---|
| Qwen3-ASR 0.6B 8bit / MLX | 5 条探针、100+3 与 20×3、VAD/长音频、UI、用户体验 | 2026-12-31 前的日常首选，换成 1.7B；内存紧或要退回时用 |
| Qwen3-ASR 1.7B 8bit / MLX | 固定集 100+3，和 0.6B 同进程逐条交替跑 | **日常首选**（stt 0.1.3 起）。中文 1.42%（0.6B 2.30%）、混读 9.84%（9.71%）、英文 2.06%（相同），静音都不编字；内存 2.68 GiB（1.32），用时多约 2–5 成。公开真人录音 215 段：和逐字稿比 2.28%（0.6B 2.70%，差距区间 -0.71 到 -0.13），更准 27 段、更差 11 段 |
| FormalASR 1.7B（听完直接出书面稿） | 公开真人录音 215 段，和 1.7B 加整理比 | 不用。对书面稿错误率 16.6% 比 17.6%，差距区间含 0；遮名读 45 句，改错或漏掉意思 9 处比 3 处，会改口吻、写错专名 |
| Fun-ASR-Nano / FunASR | 短样本、正式 100+3 与重复、VAD/长音频、UI | 中文质量备用 |
| SenseVoice / sherpa INT8 | 短样本、正式全量、VAD/长音频、UI | 极速备用 |
| Paraformer / FunASR | 短样本、正式全量；时间戳返回有越界观察 | 从常用清单过滤，保留代码与报告 |
| SenseVoice / FunASR | 短样本、正式全量、性能归因补测 | 兼容基线，日常优先 sherpa 路线 |
| whisper.cpp | base/small/large-v3/turbo/turbo Q5，CPU/Metal 共 10 配置完整测试 | 保留历史备用，不再加入日常选择 |
| faster-whisper | tiny/base/small/medium/large-v3/turbo，CPU INT8 全量 | 大模型 CPU 太慢，本机非优先；旧中止是权重准备问题，不是已证明跑不动 |
| mlx-whisper turbo | 5 条 / 37.7 秒，识别约 11.58 秒 | 可运行，但未显示替代现有路线的价值，不扩展 |
| Apple SpeechTranscriber | 可用性/语言资产、4 中文混读+3 静音+135 秒拼接 | 保留观察；静音 2/3 出字，未测英文原生资产或全量 |

## 暂缓或未做

| 方向 | 状态与原因 |
|---|---|
| FireRedASR2/2S 完整或 LLM 路线 | 资料候选，未接入实测，本机成本收益未证明 |
| WhisperX 全套 | 未实测，当前需求不需要完整对齐/说话人栈 |
| Qwen ForcedAligner | 未实测，精确字幕需求出现后再考虑 |
| 云端 ASR | 仅初步研究，未系统比价/实测，当前本地主线不纳入 |

这些是按个人需求过滤或暂缓，不是都经过测试后判定准确率更差。模型（Qwen/SenseVoice/Whisper）与运行后端（MLX/FunASR/sherpa/whisper.cpp）仍需区分

## 高优先级工程项状态

VAD 与两分钟级分段验证已做，且接入 UI；简体与词表已做。自然长中文/噪声/远场/小时级会议/精确字幕/实时流式仍未完成，按实际需求推进，不再广撒网扩模型

证据：[完整基线](../data/reports/fair-stt.md)、[MLX 探针](../data/reports/mlx-probe.md)、[补测](../data/reports/priority-stt.md)、[UI](../scripts/README.md)

## 官方来源（本轮已查阅，非新一轮维护状态调查）

- [Qwen3-ASR](https://github.com/QwenLM/Qwen3-ASR)、[mlx-audio](https://github.com/Blaizzy/mlx-audio)
- [Fun-ASR](https://github.com/QwenAudio/Fun-ASR)、[sherpa SenseVoice](https://k2-fsa.github.io/sherpa/onnx/sense-voice/index.html)
- [whisper.cpp](https://github.com/ggml-org/whisper.cpp)、[faster-whisper](https://github.com/SYSTRAN/faster-whisper)、[mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper)
- [Apple SpeechAnalyzer](https://developer.apple.com/documentation/speech/speechanalyzer)
- [OpenCC](https://github.com/BYVoid/OpenCC)、[当前纯 Python 实现](https://github.com/yichen0831/opencc-python)
