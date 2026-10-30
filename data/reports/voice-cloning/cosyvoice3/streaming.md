# CosyVoice3 streaming

## 说明

本轮只做一个较长 user 声线样例，用来观察 CosyVoice3 在当前 Mac CPU 路线下的流式输出行为。测试文本是临时生成的工程物料，不来自公开语料，已落到 [streaming-long.txt](../../../../data/input/voice-cloning/texts/streaming-long.txt)

参考声音：[tobe-voice.wav](../../../../data/input/voice-cloning/refs/user/tobe-voice.wav)，参考文本：[tobe-voice.auto.txt](../../../../data/input/voice-cloning/refs/user/tobe-voice.auto.txt)

## 产物

- direct 对照：[direct.wav](../../../../data/outputs/cosyvoice3/user/streaming/long/direct.wav)
- streaming 拼接：[streamed.wav](../../../../data/outputs/cosyvoice3/user/streaming/long/streamed.wav)
- 实时播放模拟：[realtime-sim.wav](../../../../data/outputs/cosyvoice3/user/streaming/long/realtime-sim.wav)
- chunk 原件：`data/outputs/cosyvoice3/user/streaming/long/chunks/`
- 时间线：[timeline.json](../../../../data/outputs/cosyvoice3/user/streaming/long/timeline.json)
- SenseVoice 回读：[sensevoice.txt](../../../../data/outputs/cosyvoice3/user/streaming/long/sensevoice.txt)
- benchmark 脚本：[benchmark_cosyvoice3_streaming.py](../../../../scripts/benchmark_cosyvoice3_streaming.py)

## 关键数据

```text
模型加载：6.860s
direct 总生成：144.559s
direct 音频时长：90.200s
direct RTF：1.603

streaming 首个 chunk：16.795s
streaming 总生成：489.348s
streaming 音频时长：90.240s
realtime-sim 音频时长：491.987s
streaming RTF：5.423
streaming chunk 数：24
streaming 最大播放断供：384.952s
首包相对 direct 完整生成提前：127.764s
```

## 观察

从“首包延迟”看，streaming 有价值：第一个 chunk 在 `16.795s` 出现，而 direct 完整音频要 `144.559s` 才结束

但从“能不能边生成边播”看，当前 Mac CPU 路线不理想：streaming chunk 的到达间隔常见为 `15s - 27s`，而单个 chunk 的音频时长多为 `4s` 左右，最大播放断供达到 `384.952s`。这意味着如果真实边播，用户会很快听到第一小段，但随后会长时间卡住

`streamed.wav` 是把所有 chunk 无缝拼起来后的质量检查文件，所以它从 0 秒就能播放，不包含首包等待和中途断供。`realtime-sim.wav` 才是把请求开始后的等待、chunk 到达间隔和断供空白都插进去的体验模拟文件，用来直观看“真实边播会不会卡”

SenseVoice 回读能覆盖大部分中文内容，但英文缩写和技术词明显不稳，例如 `WebGL / STT / TTS / CosyVoice3 / Qwen3-TTS` 一段被回读成 `web gains。3quein3减TTS` 附近。这不等同于生成一定错，但说明长文本 + 技术词 + streaming 拼接仍需要人工听感确认

## 结论

CosyVoice3 streaming 在当前 CPU 环境下“能跑通”，但还不能视为可用的实时播放方案。它确实提前给出首个音频块，但后续 chunk 产出速度远慢于播放速度，因此不值得现在投入前端播放器；后续如果要继续，应优先研究 Apple Silicon / MLX / Swift 或服务端 GPU 路线，再回头做前端体验验证
