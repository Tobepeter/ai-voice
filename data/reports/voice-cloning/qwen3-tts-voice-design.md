# Qwen3-TTS VoiceDesign

## 说明

本轮目标是验证“只用文字描述设计原创角色声音”是否能接入当前工程，不依赖参考音频。模型使用 `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`，提前通过 `hf download` 下载到 Hugging Face cache：

```text
~/.cache/huggingface/hub/models--Qwen--Qwen3-TTS-12Hz-1.7B-VoiceDesign
snapshot: 5ecdb67327fd37bb2e042aab12ff7391903235d3
cache size: 4.2G
```

## Prompt 设计原则

结合 Qwen3-TTS、ElevenLabs Voice Design 和 Resemble Voice Design 文档，本轮 prompt 采用固定结构：

```text
Native language + role age / gender feel + quality
Persona + emotion
Timbre / pitch / pacing / delivery
Original character boundary, avoid known character / celebrity / franchise imitation
```

注意点：

```text
明确语言，避免模型漂移
描述年龄感、音高、音色、语速、情绪和表演方式
少用具体受保护角色名，改用原创角色属性
不要用 reverb、echo、phone、tape 这类 FX 词，以免影响音质
```

## 输入

- 配置：[qwen3-tts-characters.yaml](../../../configs/voice-design/qwen3-tts-characters.yaml)
- 默认台词：[audition-zh.txt](../../../data/input/voice-design/texts/audition-zh.txt)
- runner：[run_qwen3_voice_design.py](../../../scripts/run_qwen3_voice_design.py)

## 运行结果

```text
模型加载：12.455s
总耗时：98.671s
设备：cpu
精度：float32
原创角色数：6
通用口播数：5
```

### bright-mascot

- 角色：明亮吉祥物
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/bright-mascot/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/bright-mascot/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/bright-mascot/sensevoice.txt)：`欢迎来到星光小屋，我已经把今天的惊喜都准备好了，请跟紧我，我们马上出发。😊`
- 耗时：生成 `11.759s`，音频 `6.16s`
- 听感重点：是否有高音、兴奋、弹跳感，是否像原创动画吉祥物而不是具体角色

### tiny-inventor

- 角色：小小发明家
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/tiny-inventor/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/tiny-inventor/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/tiny-inventor/sensevoice.txt)：`等一下，我刚刚想到一个新办法，只要把这颗发光的小零件装上去，机器就能重新动起来。😊`
- 耗时：生成 `12.667s`，音频 `7.6s`
- 听感重点：是否有聪明、快速思考、发明家式兴奋感

### soft-story-guide

- 角色：柔和故事向导
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/soft-story-guide/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/soft-story-guide/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/soft-story-guide/sensevoice.txt)：`别害怕，森林里的灯会一盏一盏亮起来，你只要听着风声就能找到回家的路。😊`
- 耗时：生成 `13.099s`，音频 `8.16s`
- 听感重点：是否柔和、温暖、有睡前故事感

### mischievous-sidekick

- 角色：调皮伙伴
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/mischievous-sidekick/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/mischievous-sidekick/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/mischievous-sidekick/sensevoice.txt)：`我没有闯祸，我只是提前测试了一下机关。你看门不是已经打开一半了吗？😡`
- 耗时：生成 `11.907s`，音频 `6.88s`
- 听感重点：是否调皮、喜剧节奏明确；回读带 `😡`，需要听是否过度偏生气

### calm-robot-helper

- 角色：温和机器人助手
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/calm-robot-helper/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/calm-robot-helper/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/calm-robot-helper/sensevoice.txt)：`系统检测到你有一点紧张，我会降低提示音量，并用最简单的方式陪你完成任务。😊`
- 耗时：生成 `11.016s`，音频 `6.32s`
- 听感重点：是否有轻微合成感但不刺耳，是否仍然温和可用

### dramatic-villain-kid

- 角色：小反派戏剧腔
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/dramatic-villain-kid/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/dramatic-villain-kid/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/dramatic-villain-kid/sensevoice.txt)：`你们以为这样就能阻止我的计划吗？太晚了，糖果城堡的钟声已经响起来了。😡`
- 耗时：生成 `12.403s`，音频 `7.28s`
- 听感重点：是否有夸张戏剧感、轻喜剧反派感，是否过度阴沉

## 通用口播 / 电影解说

这组不是动漫角色，而是偏短视频、电影解说、剧情复盘的通用口播声线。prompt 仍然避免模仿具体博主、具体账号或具体平台创作者，只描述通用语气、节奏和用途

### movie-recap-fast

- 类型：快节奏电影解说
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/movie-recap-fast/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/movie-recap-fast/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/movie-recap-fast/sensevoice.txt)：`3分钟看完这部高分悬疑片，男人醒来时发现自己被困在一间陌生的房子里，而桌上的倒计时只剩下最后10分钟。😡`
- 耗时：生成 `17.601s`，音频 `9.52s`
- 听感重点：是否有短视频开场钩子、快节奏、清晰推进感；回读带 `😡`，需要听是否过度紧张

### movie-recap-suspense

- 类型：悬疑电影解说
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/movie-recap-suspense/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/movie-recap-suspense/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/movie-recap-suspense/sensevoice.txt)：`接下来的这个细节，很多人第一次看都会忽略，镜子里的影子慢了半秒，也正是这一秒暴露了真正的凶手。`
- 耗时：生成 `17.789s`，音频 `11.12s`
- 听感重点：是否有克制悬疑感、关键揭示前的停顿，不要变成恐怖片腔

### movie-recap-warm

- 类型：温和治愈解说
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/movie-recap-warm/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/movie-recap-warm/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/movie-recap-warm/sensevoice.txt)：`这不是一部讲奇迹的电影，而是讲一个普通人如何在最困难的时候重新学会相信自己。`
- 耗时：生成 `13.17s`，音频 `8.08s`
- 听感重点：是否适合剧情片、治愈片、人物向解说，情绪要真诚但不过度煽情

### movie-recap-sharp

- 类型：犀利吐槽解说
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/movie-recap-sharp/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/movie-recap-sharp/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/movie-recap-sharp/sensevoice.txt)：`看到这里，你可能以为主角终于聪明了一回，结果下一秒，他又做出了全片最离谱的决定。😡`
- 耗时：生成 `10.568s`，音频 `6.24s`
- 听感重点：是否有轻吐槽、喜剧节奏和短句 punch，不要变成攻击性怒气

### movie-recap-documentary

- 类型：纪录片式电影解说
- 音频：[audition.wav](../../../data/outputs/qwen3-tts-voice-design/movie-recap-documentary/audition.wav)
- 元数据：`data/outputs/qwen3-tts-voice-design/movie-recap-documentary/audition.json`
- 回读：[sensevoice.txt](../../../data/outputs/qwen3-tts-voice-design/movie-recap-documentary/sensevoice.txt)：`镜头从城市的上空缓缓落下，故事也从这里开始，一个看似普通的选择，最终改变了所有人的命运。`
- 耗时：生成 `17.508s`，音频 `10.48s`
- 听感重点：是否成熟、稳、沉浸，适合严肃电影或故事背景介绍

## 结论

Qwen3-TTS VoiceDesign 已经能在当前 Mac CPU + float32 路线跑通。它比参考音频克隆更适合“先探索原创角色声线 / 通用口播声线”，但最终质量必须人工听感判断；SenseVoice 只能验证台词大体内容，不能判断角色是否好听、可爱、有辨识度或适合口播

下一步更合理的是：用户试听 11 条 audition，选出 1-2 条最有潜力的角色 / 口播声线，再把选中的 `audition.wav` 作为 Base voice clone 参考音频，做“VoiceDesign then Clone”的批量台词生成
