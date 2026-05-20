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
