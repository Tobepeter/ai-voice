# User Tobe Voice Test

## 输入文件

原始录音：

- [tobe-voice.m4a](../../input/voice-cloning/refs/user-tobe/tobe-voice.m4a)

转换后参考音频：

- [tobe-voice.wav](../../input/voice-cloning/refs/user-tobe/tobe-voice.wav)

自动参考文本：

- [tobe-voice.auto.txt](../../input/voice-cloning/refs/user-tobe/tobe-voice.auto.txt)

```text
这是一段声音克隆测试的样本，用来测试AI语音转录的一个效果。
```

## 音频信息

原始录音：

```text
format: m4a / AAC
sample_rate: 48000
channels: 2
duration: 13.525s
```

转换后参考音频：

```text
format: wav / pcm_s16le
sample_rate: 24000
channels: 1
duration: 13.481s
```

## 目标文本

- [zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)

```text
这是一段中文声音克隆测试，用来观察音色相似度、自然度、停顿和咬字
```

## 生成结果

生成音频：

- [zh-basic.tobe-voice.auto.wav](../../outputs/cosyvoice/user-tobe/zh-basic.tobe-voice.auto.wav)

生成元数据：

- [zh-basic.tobe-voice.auto.json](../../outputs/cosyvoice/user-tobe/zh-basic.tobe-voice.auto.json)

运行数据：

```text
prompt_text_source: auto-sensevoice
text_frontend: false
duration_sec: 10.16
load_sec: 5.012
generate_sec: 14.137
total_sec: 19.149
```

## SenseVoice 回转验收

回转文本：

- [zh-basic.tobe-voice.auto.txt](../../outputs/voice-cloning-validation/sensevoice/cosyvoice/user-tobe/sensevoice/small/zh-basic.tobe-voice.auto.txt)

```text
这是一段中文声音克隆测试，用来观察音色相似度、自然度、停顿和咬字。
```

结论：

```text
生成内容完整
声音是否像用户本人需要人工听感判断
自动参考文本路线已跑通
```
