# Qwen3-TTS Smoke

## 这篇看什么

这篇只记录 Qwen3-TTS Base voice clone 的第一轮 smoke test：

```text
参考声音 + 参考文本 + 目标文本 -> 生成声音 -> SenseVoice 回转识别
```

测试模型：

```text
Qwen/Qwen3-TTS-12Hz-0.6B-Base
Qwen/Qwen3-TTS-12Hz-1.7B-Base
```

运行环境：

```text
external/qwen3-tts/.venv
qwen-tts 0.1.1
torch 2.12.0
CPU + float32
Hugging Face cache
```

补充：`mps + float16` 试跑 0.6B 时在生成阶段失败，错误是 `probability tensor contains either inf, nan or element < 0`，因此第一轮可靠基线改用 `cpu + float32`

## 模型缓存

Tokenizer：

```text
~/.cache/huggingface/hub/models--Qwen--Qwen3-TTS-Tokenizer-12Hz
大小约 657M
```

0.6B：

```text
~/.cache/huggingface/hub/models--Qwen--Qwen3-TTS-12Hz-0.6B-Base
大小约 2.3G
```

1.7B：

```text
~/.cache/huggingface/hub/models--Qwen--Qwen3-TTS-12Hz-1.7B-Base
大小约 4.2G
```

## Case 1 public ref10s 0.6B

输入：参考声音 [ref10s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.wav)，参考文本 [ref10s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.txt)，目标文本 [zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)

输出：生成声音 [zh-basic.ref10s.0.6b.wav](../../outputs/qwen3-tts/aishell3-SSB0005/zh-basic.ref10s.0.6b.wav)，元数据 [zh-basic.ref10s.0.6b.json](../../outputs/qwen3-tts/aishell3-SSB0005/zh-basic.ref10s.0.6b.json)

回转：文本 [zh-basic.ref10s.0.6b.txt](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.ref10s.0.6b.txt)，JSON [zh-basic.ref10s.0.6b.json](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.ref10s.0.6b.json)，SRT [zh-basic.ref10s.0.6b.srt](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.ref10s.0.6b.srt)

结果：输出 `9.84s`，加载 `8.111s`，生成 `13.093s`，总计 `21.205s`，回转文本为 `这是一段中文声音，克隆测试用来观察音色相似度、自然度、停顿和咬字。`

## Case 2 user tobe-voice 0.6B

输入：参考声音 [tobe-voice.wav](../../input/voice-cloning/refs/user/tobe-voice.wav)，参考文本 [tobe-voice.auto.txt](../../input/voice-cloning/refs/user/tobe-voice.auto.txt)，目标文本 [zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)

输出：生成声音 [zh-basic.tobe-voice.0.6b.wav](../../outputs/qwen3-tts/user/zh-basic.tobe-voice.0.6b.wav)，元数据 [zh-basic.tobe-voice.0.6b.json](../../outputs/qwen3-tts/user/zh-basic.tobe-voice.0.6b.json)

回转：文本 [zh-basic.tobe-voice.0.6b.txt](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.tobe-voice.0.6b.txt)，JSON [zh-basic.tobe-voice.0.6b.json](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.tobe-voice.0.6b.json)，SRT [zh-basic.tobe-voice.0.6b.srt](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.tobe-voice.0.6b.srt)

结果：输出 `9.68s`，加载 `8.784s`，生成 `12.777s`，总计 `21.562s`，回转文本为 `这是一段中文声音，克隆测试，用来观察音色相似度、自然度、停顿和咬字。`

## Case 3 public ref10s 1.7B

输入：参考声音 [ref10s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.wav)，参考文本 [ref10s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.txt)，目标文本 [zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)

输出：生成声音 [zh-basic.ref10s.1.7b.wav](../../outputs/qwen3-tts/aishell3-SSB0005/zh-basic.ref10s.1.7b.wav)，元数据 [zh-basic.ref10s.1.7b.json](../../outputs/qwen3-tts/aishell3-SSB0005/zh-basic.ref10s.1.7b.json)

回转：文本 [zh-basic.ref10s.1.7b.txt](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.ref10s.1.7b.txt)，JSON [zh-basic.ref10s.1.7b.json](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.ref10s.1.7b.json)，SRT [zh-basic.ref10s.1.7b.srt](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.ref10s.1.7b.srt)

结果：输出 `9.28s`，加载 `10.824s`，生成 `15.592s`，总计 `26.417s`，回转文本为 `这是一段中文声音克隆测试，用来观察音色相似度、自然度、停顿和咬字。`

## Case 4 user tobe-voice 1.7B

输入：参考声音 [tobe-voice.wav](../../input/voice-cloning/refs/user/tobe-voice.wav)，参考文本 [tobe-voice.auto.txt](../../input/voice-cloning/refs/user/tobe-voice.auto.txt)，目标文本 [zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)

输出：生成声音 [zh-basic.tobe-voice.1.7b.wav](../../outputs/qwen3-tts/user/zh-basic.tobe-voice.1.7b.wav)，元数据 [zh-basic.tobe-voice.1.7b.json](../../outputs/qwen3-tts/user/zh-basic.tobe-voice.1.7b.json)

回转：文本 [zh-basic.tobe-voice.1.7b.txt](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.tobe-voice.1.7b.txt)，JSON [zh-basic.tobe-voice.1.7b.json](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.tobe-voice.1.7b.json)，SRT [zh-basic.tobe-voice.1.7b.srt](../../outputs/voice-cloning-validation/sensevoice/qwen3-tts/sensevoice/small/zh-basic.tobe-voice.1.7b.srt)

结果：输出 `8.88s`，加载 `13.575s`，生成 `14.089s`，总计 `27.666s`，回转文本为 `这是一段中文声音克隆测试，用来观察音色相似度、自然度、停顿和咬字。`

## 初步观察

内容一致性：四条都被 SenseVoice 回转为完整目标句，0.6B 出现轻微停顿/标点差异，1.7B 两条回转更干净

速度：CPU + float32 下，0.6B 单条总计约 `21s`，1.7B 单条总计约 `26-28s`；生成耗时差距不大，加载 1.7B 明显更久

设备：当前 MPS 路线不稳定，第一轮不要把 `mps + float16` 作为默认运行参数

下一步：需要人工听 `user` 两条输出，判断 0.6B 和 1.7B 哪个更像本人；如果 1.7B 没有明显听感收益，默认可以先用 0.6B 做快速探索
