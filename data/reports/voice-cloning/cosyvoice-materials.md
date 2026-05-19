# CosyVoice Materials

## 来源

```text
Dataset: shenyunhang/AISHELL-3
Revision: e1af0fa23933585f1844b3c07b71006f86589bab
Speaker ID: SSB0005
Source: https://huggingface.co/datasets/shenyunhang/AISHELL-3
```

完整物料清单：

- [voice-cloning-materials.md](../voice-cloning-materials.md)

## 参考声音

ref10s：原始声音 [ref10s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.wav)，文本 [ref10s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.txt)，实际时长 `12.98s`

```text
广州女大学生登山失联四天警方找到疑似女尸 尊重科学规律的要求
```

ref27s：原始声音 [ref27s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref27s.wav)，文本 [ref27s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref27s.txt)，实际时长 `26.613s`

```text
广州女大学生登山失联四天警方找到疑似女尸 尊重科学规律的要求 七路无人售票 黑客宣布只要拨打某一个电话 北京万科总经理刘肖的观点极具代表性
```

ref30s：原始声音 [ref30s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref30s.wav)，文本 [ref30s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref30s.txt)，实际时长 `31.64s`，超过 CosyVoice2 zero-shot 的 `<=30s` 限制

ref60s：原始声音 [ref60s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref60s.wav)，文本 [ref60s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref60s.txt)，实际时长 `63.269s`，超过 CosyVoice2 zero-shot 的 `<=30s` 限制

## 目标文本

zh-basic：[zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)

```text
这是一段中文声音克隆测试，用来观察音色相似度、自然度、停顿和咬字
```

zh-mixed：[zh-mixed.txt](../../input/voice-cloning/texts/zh-mixed.txt)

```text
这个项目会对比 CosyVoice、OpenVoice 和 GPT-SoVITS，并观察 WebGL、STT、TTS 和 2026 这些词的发音
```

zh-long：[zh-long.txt](../../input/voice-cloning/texts/zh-long.txt)

```text
今天我们验证一个本地语音生成模型，看它是否能稳定读出较长句子，并保持自然的语速和停顿
```

en-basic：[en-basic.txt](../../input/voice-cloning/texts/en-basic.txt)

```text
This is a public voice cloning baseline for checking speaker similarity and pronunciation
```
