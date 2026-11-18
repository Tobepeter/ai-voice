# Scripts

常用 voice cloning 快速测试：

```bash
node scripts/clone_voice_cosy.js --text '你好，这是一次声音克隆测试。'
node scripts/clone_voice_cosy.js --model v3 --text '你好，这是一次 CosyVoice3 测试。'
node scripts/clone_voice_qwen.js --text '你好，这是一次声音克隆测试。'
```

兼容入口也能用：

```bash
bash scripts/clone_voice_cosy.sh --text '你好，这是一次声音克隆测试。'
bash scripts/clone_voice_qwen.sh --text '你好，这是一次声音克隆测试。'
```

查看参数和示例：

```bash
node scripts/clone_voice_cosy.js --help
node scripts/clone_voice_qwen.js --help
pnpm clone:cosy --help
pnpm clone:qwen --help
```

默认参考声音：

```text
data/input/voice-cloning/refs/user/tobe-voice.wav
```

默认输出：

```text
~/Downloads/voice-cosy-YYYYMMDD-HHMMSS.wav
~/Downloads/voice-qwen-1.7b-YYYYMMDD-HHMMSS.wav
```

## 参数怎么用

你平时只需要传 `--text`。其他参数都是覆盖默认值：

```text
--voice        换参考声音
--prompt-text  指定参考声音对应文本；不传则自动找同名 .txt / .auto.txt
--target-text  从文本文件读取要生成的内容
--output       指定输出 wav 文件
--keep-meta    保留同名 JSON 元数据
```

CosyVoice 额外参数：

```text
--model v2           默认，使用 CosyVoice2-0.5B
--model v3           使用 Fun-CosyVoice3-0.5B，并自动补 CosyVoice3 prompt prefix
--model-dir          显式指定 CosyVoice 模型目录
--text-frontend     开启 CosyVoice 文本前端
--no-text-frontend  关闭文本前端，默认
```

CosyVoice3 分组测试：

```bash
uv run python scripts/run_cosyvoice3_cases.py
uv run python scripts/run_cosyvoice3_cases.py --group instruct
uv run python scripts/run_cosyvoice3_cases.py --case user-instruct-cantonese
```

CosyVoice3 streaming 对照测试：

```bash
external/CosyVoice/.venv/bin/python scripts/benchmark_cosyvoice3_streaming.py
```

对应配置：

```text
configs/voice-cloning/cosyvoice3-cases.yaml
```

Qwen3-TTS 额外参数：

```text
--model 1.7b        默认，质量优先
--model 0.6b        更快一点的小模型
--device cpu        默认，当前可靠
--dtype float32     默认，当前可靠
```

Qwen3-TTS VoiceDesign 角色试镜：

```bash
external/qwen3-tts/.venv/bin/python scripts/run_qwen3_voice_design.py
external/qwen3-tts/.venv/bin/python scripts/run_qwen3_voice_design.py --case bright-mascot
```

对应配置：

```text
configs/voice-design/qwen3-tts-characters.yaml
```

指定输出：

```bash
node scripts/clone_voice_qwen.js \
  --text '你好，这是一次声音克隆测试。' \
  --output ~/Downloads/test-qwen.wav
```

指定完整参数：

```bash
node scripts/clone_voice_qwen.js \
  --model 1.7b \
  --voice data/input/voice-cloning/refs/user/tobe-voice.wav \
  --prompt-text data/input/voice-cloning/refs/user/tobe-voice.auto.txt \
  --text '你好，这是一次完整参数测试。' \
  --output ~/Downloads/qwen-full.wav \
  --keep-meta
```

如果要从文件读取目标文本：

```bash
node scripts/clone_voice_cosy.js \
  --target-text data/input/voice-cloning/texts/zh-basic.txt \
  --output ~/Downloads/cosy-from-file.wav
```

## 语音横向对比页面

```bash
bash scripts/stt-ui.sh
# 如果端口已占用
bash scripts/stt-ui.sh --port 7861
```

打开 `http://127.0.0.1:7860`，录音或上传文件后点击「开始对比」，并排查看 Qwen、Nano、sherpa 的原文、简体与耗时。可先用「示例」测试；浏览器首次录音需要允许麦克风

依赖：主工程 `.venv` 提供 Nano/sherpa/FSMN-VAD；`.temp/playground/mlx-stt/.venv` 提供 Qwen 和 Gradio，新增 UI 依赖固定在 `configs/stt-ui-requirements.txt`。后者可用 `uv pip install --python .temp/playground/mlx-stt/.venv/bin/python -r configs/stt-ui-requirements.txt` 安装；模型沿用已经下载的全局缓存

三个模型按相同 VAD 区间顺序处理，首次按需加载并常驻复用；原始录音的规范化 WAV 和结果保存在 `data/outputs/stt-ui/<时间-随机ID>/`，不进入 Git。页面显示识别和加载耗时，首次识别可能包含预热；进程峰值不是本次调用独占内存，也不是严格基准测试。没有参考答案时不计算准确率

页面仅监听本机，不开启公网分享。停止启动命令会释放 worker；查看日志 `.temp/logs/stt-ui*.log`。录音/上传文件内容只在本机转写，长音频会自动分段；结果中的分段时间不是精确字幕边界

简体转换使用 `opencc-python-reimplemented==0.1.7` 的 `t2s`，每列单独显示转换耗时（毫秒）。JSON 的 `text` 和 `segments` 保留原文，`text_simplified` 为转换结果，`simplification_seconds` 记录转换耗时；转换器初始化不计入逐次转换耗时

「专有词汇（可选）」支持每行一个词，去除空行与重复词后传给 Qwen/Nano；sherpa 不使用热词。清空输入即取消下次请求的热词，常驻模型不保留上次词表。词表随当前页面保留，刷新后需重填；本次词表和各模型实际使用的词表记入 JSON


## 后处理调试台

```bash
bash scripts/postprocess-ui.sh
```

打开 `http://127.0.0.1:7862`，三个选项卡各自独立：

- **识别**：声音可以自己录音或上传，也可以选「合成语音」，用 macOS 自带的 `say` 念一段文字（带示例和 6 个普通话声音，合成的音频存在 `data/outputs/postprocess-ui/tts/`，可以先播放听一下）。识别调用已安装的 `stt`（Qwen），后台忙时自动等一会儿重试；提示词模板第一项是空白，选完可以直接改；热词一行一个，逐个传给 `--hotword`。合成语音念得很机械，只适合快速自测，结论以真人录音为准
- **整理**：输入文字，用本地 4B 整理，流程同 [scripts/research/postprocess/pipeline.py](research/postprocess/pipeline.py)。并排显示原模型和 LoRA（第二版，`data/models/postprocess-lora/qwen3.5-4b-v2-step300/`，本机没有就只显示原模型）两份结果；第一次使用要加载两个模型，约半分钟
- **规则**：输入文字和词表，按 `configs/postprocess/rules.yaml` 一次套用全部规则，见 [rules.py](research/postprocess/rules.py)；全部用例用 `rules_eval.py` 检查，左右对照在实验看板（http://127.0.0.1:5185/#tidy）的「规则层」

整理和规则各有一个示例下拉框，选一个就自动填入，可以再改；整理的示例取自 `configs/postprocess` 的测试物料。两者都会用红色标出删掉的、绿色标出新加的

依赖：和语音对比页面共用 `.temp/playground/mlx-stt/.venv`，另需 `mlx-lm`，已写进 `configs/stt-ui-requirements.txt`。每次的音频、配置和各层输出保存在 `data/outputs/postprocess-ui/<时间-随机ID>/`，不进入 Git；日志在 `.temp/logs/postprocess-ui.log`

## STT 构建

`python3 scripts/build-stt.py`（或 `pnpm build:stt`）：构建自带 Python 的独立版（`dist/bundle/stt`、`dist/stt-*.zip`），复制到 `~/.local/share/stt`，`~/.local/bin/stt` 是启动脚本；`--dev` 构建用工程环境的开发版 `dist/stt`。不下载模型。命令说明见 [stt](../docs/stt-cli.md)

## STT 研究与复现

环境准备、全局缓存和构建输入见 [复现说明](../docs/reproducibility.md)。Qwen / MLX / VAD / 长音频 / Apple 的历史配方已从临时目录整理到 [research/stt](research/stt/README.md)，日常使用不需要重跑这些实验

原 20 配置评测的 `prepare_fair_stt.py`、`run_fair_stt.py`、`fair_stt_report.py` 沿用 [统一协议](../docs/stt-benchmark-protocol.md)。原始音频和全量输出不提交；报告生成与整理后的版本管理报告分开，避免覆盖当前结论
