# Voice Cloning Validation

## 当前方法

voice cloning 的主观指标仍然需要人工听：

```text
像不像
自然度
停顿
咬字
情绪和语气是否稳定
```

机器验收只做辅助，当前先用 SenseVoice 验证生成音频是否读出了目标文本

## CosyVoice2 / AISHELL-3 SSB0005 / zh-basic.ref10s

生成音频：

- [zh-basic.ref10s.wav](/Users/tobe/Desktop/work/ai/ai-voice/data/outputs/cosyvoice/aishell3-SSB0005/zh-basic.ref10s.wav)

目标文本：

- [zh-basic.txt](/Users/tobe/Desktop/work/ai/ai-voice/data/input/voice-cloning/texts/zh-basic.txt)

SenseVoice 输出：

- [zh-basic.ref10s.txt](/Users/tobe/Desktop/work/ai/ai-voice/data/outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref10s.txt)
- [zh-basic.ref10s.json](/Users/tobe/Desktop/work/ai/ai-voice/data/outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref10s.json)
- [zh-basic.ref10s.srt](/Users/tobe/Desktop/work/ai/ai-voice/data/outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref10s.srt)

识别结果：

```text
这是一段中文声音克隆测试，用来观察音色相似度、自然度、停顿和咬字。
```

结论：

```text
内容回转正确
机器侧可以确认文本内容没有明显漏读、错读
声音相似度仍需要人工听感
```

## CosyVoice2 / AISHELL-3 SSB0005 / zh-basic.ref27s

生成音频：

- [zh-basic.ref27s.wav](/Users/tobe/Desktop/work/ai/ai-voice/data/outputs/cosyvoice/aishell3-SSB0005/zh-basic.ref27s.wav)

SenseVoice 输出：

- [zh-basic.ref27s.txt](/Users/tobe/Desktop/work/ai/ai-voice/data/outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref27s.txt)

识别结果：

```text
这是一段中文声音克隆测试用来观察音色相似度。
```

结论：

```text
内容不完整
这条不适合作为稳定 baseline
```

## CosyVoice2 / AISHELL-3 SSB0005 / zh-basic.ref27s.no-text-frontend

生成音频：

- [zh-basic.ref27s.no-text-frontend.wav](/Users/tobe/Desktop/work/ai/ai-voice/data/outputs/cosyvoice/aishell3-SSB0005/zh-basic.ref27s.no-text-frontend.wav)

SenseVoice 输出：

- [zh-basic.ref27s.no-text-frontend.txt](/Users/tobe/Desktop/work/ai/ai-voice/data/outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref27s.no-text-frontend.txt)

识别结果：

```text
这是一段中文声音克隆测试，用来观察音色相似度、自然度、停顿和咬字。
```

结论：

```text
内容回转正确
当前建议把 ref27s + text_frontend=False 作为 CosyVoice2 的较长参考音频 smoke baseline
```
