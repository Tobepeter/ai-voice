# 环境准备与可重建性

更新：2026-10-30。以 macOS / Apple Silicon 为当前验证平台；本机基线 M4 Max / 64 GiB。此文记录手动准备步骤，`stt` 及构建命令不会自动安装依赖或下载模型

## Git 保存哪些内容

| 保存到 Git | 仅保留在本机 |
|---|---|
| 源码、测试、构建与评测脚本、配置、`uv.lock` | `.venv`、MLX 环境、模型缓存、`dist` |
| 精简报告、来源、样本 ID、参考文本、文件哈希、选定结果摘要 | 原始音频、规范化 WAV、完整逐条推理输出、日志、重复报告 |
| 第三方源码 URL 与固定提交 | `external/` 中的源码 checkout、子模块、权重与环境 |

[证据索引](../data/reports/stt-evidence/README.md)是从本地既有实验提取的快照，不是本轮新测试。任务讨论和接力留在 `.temp/tasks/ai-voice/`，正式结论放在 `docs/` 与 `data/reports/`

## 从新 checkout 准备日常 CLI

在项目根目录执行；先自行准备 Python 3.11+、uv，独立版编译 FFmpeg 还要 Xcode 命令行工具（clang、make），开发版要 PATH 中的 FFmpeg

日常用的独立版只需要 uv：构建时按 `configs/stt-bundle-requirements.txt` 自动在 `.temp/build/stt-env` 建打包环境。下面两个环境给开发版和研究脚本用，预热录音的下载脚本也用主环境

```bash
uv sync --locked --extra benchmark --extra materials
uv venv --python 3.11 .temp/playground/mlx-stt/.venv
uv pip install --python .temp/playground/mlx-stt/.venv/bin/python -r configs/stt-ui-requirements.txt
```

转写后处理研究另需 `--extra postprocess`（mlx-lm），见 [配方](../scripts/research/postprocess/README.md)。主环境 `benchmark` extra 包含 OpenCC，构建需要它；仅 `uv sync` 不够。`materials` 用于准备预热样本。主环境有 `uv.lock`；MLX UI 仅固定直接依赖，不是完整传递依赖锁。历史 MLX 探针环境快照见 [mlx-requirements.txt](../data/reports/stt-evidence/mlx-requirements.txt)，它早于 UI / OpenCC，不能直接替代 UI 依赖文件

自行准备以下全局模型缓存，必要文件、大小和 sha256 在 [catalog.py](../src/ai_voice/catalog.py)，`stt check` 缺什么会给出下载命令。缓存位置可以用 `HF_HOME` / `HF_HUB_CACHE` / `MODELSCOPE_CACHE` 改，规则和两个平台的库一致

| 模型 | 来源 / 版本 | 默认缓存 |
|---|---|---|
| Qwen | 魔搭 `mlx-community/Qwen3-ASR-0.6B-8bit`（master，文件和 HF 一致）或 HF 同名，`89e96d92ba34aca20b3e29fb10cc284097d1219f` | `~/.cache/modelscope/hub/models` 或 `~/.cache/huggingface/hub` |
| sherpa SenseVoice INT8 | HF `csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17`，`2365baeacb507f821a0c8120fcee3d484dba7a07` | 同上 |
| Nano | ModelScope `FunAudioLLM/Fun-ASR-Nano-2512`，主权重 SHA256 `81fec8616083c69377f3ceef36aba3655660ee0ca69a5d4a1e9810cd340ca499` | `~/.cache/modelscope/hub/models` |
| stt 切段 FSMN-VAD（onnx） | ModelScope `iic/speech_fsmn_vad_zh-cn-16k-common-onnx`，用其中的 `model_quant.onnx` | 同上 |
| 研究脚本的 FSMN-VAD（PyTorch） | ModelScope `iic/speech_fsmn_vad_zh-cn-16k-common-pytorch`，stt 不再用 | 同上 |

下载可以手动调用平台的 `snapshot_download`；HF 指定表中 revision，ModelScope 保留原缓存目录层级。Nano 主权重哈希由 [适配器](../src/ai_voice/stt/engines/funasr_models.py)校验，HF 同名 Nano 权重不能替代。ModelScope 的完整配置/分词器和 VAD 尚没有完整冻结清单，这是跨机器精确复现的缺口。`stt check` 只查文件在不在、大小对不对，不算哈希

准备预热录音：

```bash
.venv/bin/python scripts/download_materials.py --only zh-clean-001
```

该命令会下载公开样本，并重写本地 `materials-manifest.md/json`；在已有实验 checkout 执行前保留原清单。样本来源在 [物料清单](../data/reports/materials-manifest.md)，现有 4.229 秒 WAV 的 SHA256：`ca346fa303384d6184afdb4a2d51a5a3fe89afbd900e86f36be038a35f3b336a`。数据源没有固定 revision；重下后哈希不一致时不能当成原冻结样本

环境和录音准备好后：

```bash
python3 scripts/build-stt.py
~/.local/bin/stt --help
~/.local/bin/stt check
# 可选真实加载验收，会启动后台并占用模型内存
~/.local/bin/stt warmup --json
~/.local/bin/stt stop
```

默认产物是自带 Python、依赖和 FFmpeg（官方源码编译的 LGPL 版，源码 sha256 写在构建脚本里）的独立版，复制到 `~/.local/share/stt`，`~/.local/bin/stt` 是启动脚本，不覆盖其他同名命令；不含模型。`--dev` 构建的开发版 zipapp 绑定工程里的环境，移动工程后要重建。详细合同见 [CLI 文档](stt-cli.md)。页面用 `bash scripts/stt-ui.sh`，独立于 CLI 后台；后处理调试台用 `bash scripts/postprocess-ui.sh`，同一个 MLX UI 环境，另需 mlx-lm（已写进 UI 依赖文件），语音层直接调用已安装的 `stt`

## 重跑研究

- 原 20 配置：[协议](stt-benchmark-protocol.md)、`scripts/prepare_fair_stt.py`、`scripts/run_fair_stt.py`、`scripts/fair_stt_report.py`
- Qwen / MLX / VAD / 长音频 / Apple：[研究脚本与执行顺序](../scripts/research/stt/README.md)
- 固定样本清单：[fair-manifest.json](../data/reports/stt-evidence/fair-manifest.json)，包含公开来源、许可记录、split、行号、参考和原音/处理后哈希

原始音频与全量输出没有进入 Git。精确核对旧结果需要另行保留原 `data/input/fair-stt/` 和 `data/outputs/`；只有清单无法还原音频字节。可按来源/ID 再下载并逐文件校验，但原采集脚本面向当前数据集 Viewer，没有按已归档清单自动恢复所有旧字节的功能。随机种子相同也不保证数据源变化后仍是同一批样本

复现脚本仍沿用日期目录，并非通用评测框架；重跑会覆盖部分输出。先保留旧实验或在独立 checkout 准备新一轮，不能混用不同输入、权重、依赖的结果。原 runner 跳过已有完整配置；要完整重测，应使用干净输出目录。只需日常 CLI 时无需重跑 20 配置，也无需准备所有历史模型

可重建状态：代码与 CLI 构建配方可检查，主环境依赖锁已保存；MLX 传递依赖、部分模型完整版本与数据集 revision 尚未全部锁定。当前不宣称已在空机器完成全套重建，也不保证速度/文本逐字复现。已验证的历史结果与本次文档/脚本检查分开记录
