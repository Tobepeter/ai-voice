# AI Voice

本地语音实验与轻量 STT 命令工程。日常默认 **Qwen3-ASR 1.7B 8bit / MLX**，Nano 为质量备用，sherpa 为极速备用；保留 TTS / 声线复刻探索

当前使用判断、错误率与测量边界见 [STT 选型](docs/stt-research.md)。固定测试集上 Nano 的中文、英文错误率更低，Qwen 的日常优先级综合了用户朗读体验、速度与内存

## 日常 STT 命令

```bash
python3 scripts/build-stt.py
stt --help
stt transcribe ./audio.wav
# Qwen 可选：--system-prompt "当前讨论主题"；屏幕上下文使用 --context-stdin
stt warmup
# 可选：stt warmup --idle-timeout 1800；-1 表示不自动释放。只要识别用 --only asr，释放用 stt release
stt transcribe ./audio.wav --tidy --rules   # 可选：识别后用本地 4B 整理，再套用规则
```

首次准备环境、模型和预热音频见 [复现与环境准备](docs/reproducibility.md)，完成后再执行上面的构建命令

构建出自带 Python、依赖和 FFmpeg 的独立版（约 495 MB，zip 约 193 MB），复制到 `~/.local/share/stt`，`~/.local/bin/stt` 是启动脚本；产物在 `dist/`，忽略提交。只带 Qwen，模型不打包，从 Hugging Face / 魔搭的标准缓存读，缺了直接报错，`stt check` 会给出下载命令。要比较 Nano / sherpa 用 `--dev` 构建开发版。详细命令、后台与缓存约定见 [stt 使用说明](docs/stt-cli.md)

下方 `ai-voice` 命令是历史实验入口，与新 `stt` 的默认模型、离线加载和输出行为不同

## 快速入口

- **实验看板**：`pnpm dev` 后打开 http://127.0.0.1:5185 ，听录音、看各模型结果和切段；数据先用 `pnpm showcase:export` 从本地实验结果导出（不进 Git），代码在 `showcase/`
- [STT 当前选型](docs/stt-research.md) / [候选完成状态](docs/stt-candidates.md)
- [环境准备与可重建性](docs/reproducibility.md)
- [评测协议](docs/stt-benchmark-protocol.md) / [Qwen、VAD 与长音频补测](data/reports/priority-stt.md)
- [CLI 使用](docs/stt-cli.md) / [UI 与脚本](scripts/README.md)：含语音对比页面和后处理调试台
- [热词、提示词与屏幕文字](docs/stt-hotwords.md)：传多少、怎么分、自动学习放哪里，给调用 stt 的应用看
- [转写后处理研究](docs/postprocess-research.md)：改口、列表、口头禅整理的测试物料、期望与当前结论
- [snd 音效命令](snd/README.md)：earshot 的常驻包装，做音效、听声音，给 agent 用（`snd skill show`）
- [报告索引](data/reports/README.md)
- [faster-whisper 观察汇总](data/reports/faster-whisper-observation.md)
- [faster-whisper 模型比较](data/reports/faster-whisper-model-comparison.md)
- [SenseVoice 观察汇总](data/reports/sensevoice-observation.md)
- [whisper.cpp 观察汇总](data/reports/whisper-cpp-observation.md)
- [voice cloning 物料清单](data/reports/voice-cloning-materials.md)
- [测试物料清单](data/reports/materials-manifest.md)

## 工程结构

```text
ai-voice/
├── README.md
├── docs/                  # 使用、选型、复现与评测协议
├── configs/               # 引擎、模型、评估、运行参数配置
├── data/                  # 本地样例、输入和输出，大文件默认不提交
├── scripts/               # 可直接执行的工程脚本
├── src/ai_voice/          # 可复用 Python 包代码
├── tests/                 # 单元测试和小样例回归测试
└── .temp/tasks/ai-voice/  # 任务接力文档，不放正式工程内容
```

## 文件存放与 Git 边界

- 模型使用固定的用户级缓存：Hugging Face 为 `~/.cache/huggingface/hub`，现有 ModelScope 模型为 `~/.cache/modelscope/hub`；新增模型优先复用已有缓存机制，记录来源、版本和路径，不随意增加下载位置
- 本项目统一承接实验：输入物料放 `data/input/`，参考文本放 `data/transcripts/`，中间片段放 `data/segments/`，机器结果放 `data/outputs/{engine}/{model}/`
- Git 应保留代码、配置、依赖锁文件、下载/复现脚本、物料来源清单及精简的结论报告；模型、运行环境、音视频、中间结果和重复生成产物默认不提交
- `data/reports/` 的 Markdown 报告与明确列入白名单的结果摘要进入版本管理；[STT 证据](data/reports/stt-evidence/README.md)保留来源、参考、哈希、版本和指标，不收录原音或完整推理输出
- `external/` 第三方源码与环境全部忽略，只保留 [来源与固定版本](external/README.md)；`.gitignore` 不会取消对既有已跟踪文件的跟踪
- `.temp/` 是本地辅助与任务接力目录，不进入 Git；跨机器需要的必要说明应同时体现在受版本管理的 README、配置或报告中

## SenseVoice / sherpa-onnx 本地对照

已完成首轮测试，见 [对照报告](data/reports/sherpa-onnx-observation.md)

```bash
uv sync
uv run ai-voice transcribe --engine sherpa-onnx data/input/zh-clean-001.wav
uv run python scripts/benchmark_stt.py --engine sensevoice
uv run python scripts/benchmark_stt.py --engine sherpa-onnx
```

首次运行按固定 revision 下载官方文档链接的 SenseVoice INT8 转换模型到 Hugging Face 全局缓存，只取权重、词表和许可文件，不复制到项目。引擎使用 CPU / 4 线程 / 自动语言 / ITN，批量输入复用同一个识别器

当前适配范围为非空、16 kHz、30 秒以内音频，多声道取均值；长音频需先分段。普通结果在 `data/outputs/sherpa-onnx/sensevoice-int8-2024-07-17/`；对照结果在 `data/outputs/stt-comparison/{engine}/{model}/`，均不进入 Git

JSON 的 `metadata.raw_result` 保留 token、timestamps 等原始字段。SRT 仍使用整段区间，不将 token 时间点伪装成已验证的逐句字幕。YAML 配置文件仅记录引擎约定，当前 CLI 不读取这些文件

## Paraformer / Fun-ASR-Nano

```bash
uv run ai-voice transcribe --engine paraformer data/input/zh-clean-001.wav
uv run ai-voice transcribe --engine fun-asr-nano data/input/zh-clean-001.wav
uv run python scripts/benchmark_stt.py --engine paraformer
uv run python scripts/benchmark_stt.py --engine fun-asr-nano
```

均已完成 8 条短音频实测，详见 [对照报告](data/reports/paraformer-nano-observation.md)。CPU / 4 线程 / FP32；当前只接收非空 16 kHz、30 秒以内音频，模型一次加载后复用，结果按引擎和模型分类

Paraformer 使用固定 Hugging Face revision；Nano 使用已存在的 ModelScope 全局缓存与明确 SHA256 的完整权重，两个平台的 Nano 权重不能混用。FunASR 已更新至 uv.lock 中的 1.4.17。JSON 保留原始时间区间，部分边界越界，SRT 暂仍整段输出，不代表已完成逐句字幕

## 测试物料

当前统一评测采用 100 条真人语音 + 3 条静音，入口见下一节；另保留 8 条历史公开样本，用于第一轮 STT 工程烟测：

```text
data/input/zh-clean-001.wav ... zh-clean-005.wav
data/input/en-clean-001.wav ... en-clean-003.wav
data/transcripts/zh-clean-001.txt ... zh-clean-005.txt
data/transcripts/en-clean-001.txt ... en-clean-003.txt
data/reports/materials-manifest.md
```

重新下载：

```bash
uv run --extra materials python scripts/download_materials.py
```
## 统一 STT 评测

2026-10-30 已完成 6 引擎 / 20 配置、3260 次正式调用，该阶段质量主线选 Nano、快速模式选 sherpa；随后 Qwen 全量补测与用户朗读完成，日常改为优先 Qwen，见 [当前选型](docs/stt-research.md)。原阶段全量对照见 [报告](data/reports/fair-stt.md)。原音、参考文本与固定处理后的输入放在 `data/input/fair-stt/`，逐条输出、CSV 与进程日志放在 `data/outputs/fair-stt/`，模型仍使用全局缓存

```bash
uv sync --locked --extra benchmark
# 新采集会使用当时的数据集版本；复核旧结果应直接使用已冻结的 manifest 与音频
uv run --extra benchmark python scripts/prepare_fair_stt.py
mkdir -p .temp/files
clang++ -std=c++17 -dynamiclib scripts/benchmark_whisper.cpp -o .temp/files/benchmark-whisper.dylib -I/opt/homebrew/include -L/opt/homebrew/lib -lwhisper -lggml
uv run --extra benchmark python scripts/run_fair_stt.py
uv run --extra benchmark python scripts/fair_stt_report.py
uv run --extra benchmark python -m unittest discover -s tests -v
```

运行前需准备配置中对应的完整模型缓存及 Homebrew whisper.cpp 1.8.4；worker 离线加载，下载时间不计入性能。runner 会跳过已完整结束的配置，失败项会保留日志；若改变输入、模型或推理条件，应使用新的结果目录，不能混合不同轮次。评测用原生桥接仅为复用模型实例，日常 CLI 保持现有行为
