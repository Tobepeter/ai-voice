# AI Voice

工程级 AI 语音实验目录，当前主线聚焦 STT：语音识别、音频预处理、VAD、分段、时间戳、批量转写、模型服务化和个人 wrapper 的持续验证

当前任务入口：

```text
.temp/tasks/ai-voice/ai-voice.md
```

接力进度：

```text
.temp/tasks/ai-voice/progress.md
```

本目录从 `speech-tools` 任务拆出。`speech-tools` 继续保留轻量 CLI 工具调研；本目录用于更重的模型工程和声线复刻专项

## 工程结构草案

```text
ai-voice/
├── README.md
├── configs/               # 引擎、模型、评估、运行参数配置
├── data/                  # 本地样例、输入和输出，大文件默认不提交
├── scripts/               # 可直接执行的工程脚本
├── src/ai_voice/          # 可复用 Python 包代码
├── tests/                 # 单元测试和小样例回归测试
└── .temp/tasks/ai-voice/  # 任务接力文档，不放正式工程内容
```

## 当前测试物料

已下载两条小规模公开样本，用于第一轮 STT 工程烟测：

```text
data/input/zh-clean-001.wav
data/input/en-clean-001.wav
data/transcripts/zh-clean-001.txt
data/transcripts/en-clean-001.txt
data/reports/materials-manifest.md
```

重新下载：

```bash
uv run --extra materials python scripts/download_materials.py
```
