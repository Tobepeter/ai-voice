# 2026-10-30 STT 研究配方

从 `.temp/scripts` 提升到项目的历史实验源码。保留推理参数与计分逻辑，仅调整脚本互相引用的位置、模型下载输出目录创建，以及两份报告的生成位置。已做语法与路径检查；本次整理没有重新下载模型或跑推理

所有命令从项目根执行，先按 [复现说明](../../../docs/reproducibility.md)准备环境与预热音频。它们是一次实验的配方，不是用户 CLI，不保证自动处理缺文件、断点和所有依赖；缺失需自行准备

## 输入与模型

需要原 `data/input/fair-2026-10-30/` 的 manifest、audio、original 和 reference。Git 内 [清单副本](../../../data/reports/stt-evidence/fair-manifest.json)用于核验，不含音频。历史基线模型按 [协议](../../../docs/stt-benchmark-protocol.md)准备；Nano/sherpa/VAD 沿用全局缓存

```bash
mkdir -p data/outputs/mlx-probe-2026-10-30 data/outputs/priority-stt-2026-10-30
# 显式联网下载两个历史探针模型，并生成当前机器路径的 models.json
.temp/playground/mlx-stt/.venv/bin/python scripts/research/stt-2026-10-30/download-mlx-probe.py
```

固定 Qwen 0.6B 8bit 和 Whisper turbo 的 revision，保存路径到 `data/outputs/mlx-probe-2026-10-30/models.json`。该下载命令会准备两者；仅使用日常 Qwen CLI 时无需执行此历史双模型下载。不能把去除路径的归档 `mlx-models.json` 当作运行时清单

## 执行顺序

```bash
# 1. MLX 两模型各 5 条探针
python3 scripts/research/stt-2026-10-30/run-mlx-probe.py

# 2. Qwen 100+3，另 20 条重复三轮，共 163 次
.temp/playground/mlx-stt/.venv/bin/python scripts/research/stt-2026-10-30/qwen-full.py qwen
```

长音频输入还需原始 MP3，手动放到 `.temp/files/voice-reference-sources/samples/librivox-alice-00-128kb.mp3`。来源：<https://archive.org/download/aliceinwonderland_drama_1310_librivox/aliceinwonderland_00_gerstenberg_128kb.mp3>。它是约 125 秒的连续英文音频，没有逐字标准答案

```bash
# 3. 生成中文受控拼接与英文规范化文件，再做 VAD
.venv/bin/python scripts/research/stt-2026-10-30/prepare-vad-probe.py
.venv/bin/python scripts/research/stt-2026-10-30/vad-probe.py

# 4. 三模型顺序运行长音频和短集 VAD+ASR
python3 scripts/research/stt-2026-10-30/run-long-probe.py
python3 scripts/research/stt-2026-10-30/run-vad-asr-probe.py

# 5. 摘要（依赖已有 Qwen/VAD/长音频输出）
.venv/bin/python scripts/research/stt-2026-10-30/priority-summary.py
```

Apple 的 `apple-probe.swift` 是单文件输入探针，需要支持 SpeechAnalyzer / SpeechTranscriber 的 macOS / Swift SDK 与已准备语言资产，未封装自动资产安装。编译到 `.temp/files/` 后以 WAV 路径和可选语言 `zh_CN` 调用，stdout 为 JSON；本轮未重编译 Swift

历史 Apple `apple.json` / `apple-extra.json` 是多次调用结果的汇总，不由上述 Python runner 生成；每条外层为 `case_id` 和 `result`，result 为 Swift 输出。生成完整补测报告前需要恢复这两个既有文件，或按原样本顺序自行采集；不能用空结果冒充已测

## 报告生成

`report-mlx-probe.py` 依赖 MLX 两份结果和原基线 Nano/sherpa/Whisper turbo Q5 的 `rows.jsonl`。`report-priority-stt.py` 依赖基线 summary/rows、Qwen、VAD、三模型分段结果及 Apple 汇总

```bash
.venv/bin/python scripts/research/stt-2026-10-30/report-mlx-probe.py
.venv/bin/python scripts/research/stt-2026-10-30/report-priority-stt.py
```

生成报告各自写入 `data/outputs/{mlx-probe,priority-stt}-2026-10-30/report.generated.md`，也会更新同目录 comparison/vad-scores JSON；不会覆盖正式报告或任务文档。自动生成正文保留当时的阶段判断，不能替代 [当前选型](../../../docs/stt-research.md)

脚本输出目录固定日期且可能覆盖已有记录，原始数据请先备份，推荐在独立 checkout 复现实验。此次没有把探针扩展成通用框架，也未把实验下载逻辑接入离线 `stt`
