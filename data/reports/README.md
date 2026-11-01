# 实验报告

## 当前结论与复现

- [STT 当前选型](../../docs/stt-research.md)：日常 Qwen，Nano / sherpa 备用；固定集错误率与日常优先级分开
- [高优先级补测](priority-stt-2026-10-30.md)：Qwen 163 次、Apple、VAD 和两分钟级长音频
- [MLX 首轮探针](mlx-probe-2026-10-30.md)：5 条小样本，保留当时观察
- [证据快照](stt-evidence/README.md)：样本清单、版本、哈希、性能与计分摘要
- [转写后处理小模型](postprocess-llm.md)：改口、列表、口头禅整理；首选 Qwen3.5 4B 4bit + 示范对话 + 前缀缓存，每句约 0.1–0.2 秒
- [复现说明](../../docs/reproducibility.md) / [评测协议](../../docs/stt-benchmark-protocol.md) / [研究脚本](../../scripts/research/stt-2026-10-30/README.md)

本目录 Markdown 与明确允许的证据文件可提交。下文的原音、答案和完整输出路径指本机材料，不包含在 Git checkout；报告中的旧阶段结论应结合当前选型阅读

## 历史报告

- [2026-10-30 STT 统一重测](./fair-stt-2026-10-30.md)：100 条真人语音 + 3 条静音，6 引擎 / 20 配置，CPU 与 Metal 分列；报告保留指标，完整原音、答案和逐条输出留在本机

- [paraformer-nano-observation.md](./paraformer-nano-observation.md)：Paraformer / Fun-ASR-Nano 的 8 条实测、速度内存、模型版本差异和时间区间越界观察

- [sherpa-onnx-observation.md](./sherpa-onnx-observation.md)：SenseVoice INT8 接入、8 条短音频与 FunASR 的文字、耗时、内存及 token 时间戳对照

- [materials-manifest.md](./materials-manifest.md)：当前测试物料清单
- [faster-whisper-observation.md](./faster-whisper-observation.md)：原始物料与 base / small 生成结果聚合观察
- [faster-whisper-model-comparison.md](./faster-whisper-model-comparison.md)：tiny / base / small / medium / large 模型比较状态
- [sensevoice-observation.md](./sensevoice-observation.md)：SenseVoiceSmall 中文主测和英文 smoke test 聚合观察
- [whisper-cpp-observation.md](./whisper-cpp-observation.md)：whisper.cpp CLI 的 base / small 中文主测和英文 smoke test 聚合观察
- [voice-cloning-materials.md](./voice-cloning-materials.md)：voice cloning 公共参考声音和目标文本清单
- [voice-cloning-observation.md](./voice-cloning-observation.md)：CosyVoice2 macOS smoke test、生成产物和人工观察入口
- [voice-cloning-validation.md](./voice-cloning-validation.md)：CosyVoice2 生成音频的 SenseVoice 回转识别验收
- [voice-cloning/README.md](./voice-cloning/README.md)：voice cloning 拆分报告入口
- [voice-cloning/cosyvoice-benchmark.md](./voice-cloning/cosyvoice-benchmark.md)：CosyVoice2 模型加载、声音注册和批量生成耗时
## 本机生成产物（Git 不包含）

- [base 生成产物](../outputs/faster-whisper/base/)：`faster-whisper` base 的 `txt/json/srt`
- [small 生成产物](../outputs/faster-whisper/small/)：`faster-whisper` small 的 `txt/json/srt`
- [SenseVoiceSmall 生成产物](../outputs/sensevoice/small/)：`SenseVoiceSmall` 的 `txt/json/srt`
- [whisper.cpp base 生成产物](../outputs/whisper-cpp/base/)：`whisper.cpp` base 的 `txt/json/srt`
- [whisper.cpp small 生成产物](../outputs/whisper-cpp/small/)：`whisper.cpp` small 的 `txt/json/srt`
- [CosyVoice2 生成音频](../outputs/cosyvoice/aishell3-SSB0005/)：`CosyVoice2-0.5B` 的 voice cloning smoke test wav/json
- [CosyVoice2 benchmark 生成音频](../outputs/cosyvoice-benchmark/aishell3-SSB0005/)：`CosyVoice2-0.5B` 的批量生成耗时测试 wav
- [CosyVoice2 回转验收](../outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/)：生成音频的 SenseVoice 验收输出
