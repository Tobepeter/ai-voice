# CosyVoice3 Observation

## 总览

本轮测试使用 `FunAudioLLM/Fun-CosyVoice3-0.5B-2512`，模型通过 Hugging Face cache 下载，并用 symlink 暴露给 CosyVoice 源码目录：

```text
external/CosyVoice/pretrained_models/Fun-CosyVoice3-0.5B
```

57 条样例全部跑通，覆盖：

- [zero-shot.md](./zero-shot.md)：普通中文声音克隆
- [cross-lingual.md](./cross-lingual.md)：跨语言 / 跨文本形态测试
- [multilingual.md](./multilingual.md)：官方 9 种常见语言的 user 声线样例
- [instruct.md](./instruct.md)：26 条官方源码推荐 instruct prompt 全覆盖
- [fine-grained.md](./fine-grained.md)：18 条文本内控制 token 和发音修补样例
- [streaming.md](./streaming.md)：一个长文本样例的 direct vs streaming 时间线对照

机器运行记录：

```text
data/reports/voice-cloning/cosyvoice3/run-results.json
```

## Instruct 覆盖

```text
方言 / 口音 17 条：广东话、东北话、甘肃话、贵州话、河南话、湖北话、湖南话、江西话、闽南话、宁夏话、山西话、陕西话、山东话、上海话、四川话、天津话、云南话
音量 2 条：尽可能大声、非常轻声
语速 2 条：尽可能慢、尽可能快
情绪 3 条：开心、伤心、生气
风格 2 条：小猪佩奇风格、机器人方式
```

## 术语边界

```text
cross-lingual 是能力类型：参考声音和目标文本可以跨语言，例如中文参考声音读英文
multilingual 是测试覆盖方式：把官方支持的多个语言逐个出样例，形成语言覆盖矩阵
```

本轮 `multilingual` 组底层仍然使用 `cross-lingual` 推理接口，只是测试目的不同：它不是单独证明“能跨语言”，而是系统覆盖官方 9 种常见语言

## 当前结论

CosyVoice3 base 0.5B 在当前 Mac CPU 路线可以跑通。当前已生成 `57` 条常规分组音频，其中 multilingual `9` 条、instruct `26` 条、fine-grained `18` 条全部成功。另有 streaming 长文本对照样例 1 组。单条加载大多约 `4.3s - 6.9s`，生成耗时随文本、语言和指令变化较大

SenseVoice 回转识别显示，大部分中文内容可回转；`zh-mixed` 的英文缩写 / 项目名回转较差，这更像“生成音频 + ASR 回转”共同造成的观察点，需要人工听感判断

Streaming 长文本对照显示，当前 CPU 路线下首个 chunk 可以明显早于 direct 完整生成，但后续 chunk 产出远慢于播放速度，实时播放会断供；因此暂不值得先做前端播放器

下一步人工听感优先听：

- `data/outputs/cosyvoice3/user/zero-shot/zh-basic.wav`
- `data/outputs/cosyvoice3/user/cross-lingual/en-basic.wav`
- `data/outputs/cosyvoice3/user/multilingual/zh.wav`
- `data/outputs/cosyvoice3/user/multilingual/en.wav`
- `data/outputs/cosyvoice3/user/multilingual/ja.wav`
- `data/outputs/cosyvoice3/user/multilingual/ko.wav`
- `data/outputs/cosyvoice3/user/multilingual/de.wav`
- `data/outputs/cosyvoice3/user/multilingual/es.wav`
- `data/outputs/cosyvoice3/user/multilingual/fr.wav`
- `data/outputs/cosyvoice3/user/multilingual/it.wav`
- `data/outputs/cosyvoice3/user/multilingual/ru.wav`
- `data/outputs/cosyvoice3/user/instruct/cantonese.wav`
- `data/outputs/cosyvoice3/user/instruct/dongbei.wav`
- `data/outputs/cosyvoice3/user/instruct/shanghai.wav`
- `data/outputs/cosyvoice3/user/instruct/fast.wav`
- `data/outputs/cosyvoice3/user/instruct/slow.wav`
- `data/outputs/cosyvoice3/user/instruct/loud.wav`
- `data/outputs/cosyvoice3/user/instruct/sad.wav`
- `data/outputs/cosyvoice3/user/instruct/angry.wav`
- `data/outputs/cosyvoice3/user/instruct/robot.wav`
- `data/outputs/cosyvoice3/user/fine-grained/breath.wav`
- `data/outputs/cosyvoice3/user/fine-grained/quick-breath.wav`
- `data/outputs/cosyvoice3/user/fine-grained/laughter-token.wav`
- `data/outputs/cosyvoice3/user/fine-grained/laughter-span.wav`
- `data/outputs/cosyvoice3/user/fine-grained/cough.wav`
- `data/outputs/cosyvoice3/user/fine-grained/sigh.wav`
- `data/outputs/cosyvoice3/user/fine-grained/vocalized-noise.wav`
- `data/outputs/cosyvoice3/user/fine-grained/pinyin-hotfix.wav`
- `data/outputs/cosyvoice3/user/fine-grained/pinyin-zhong.wav`
- `data/outputs/cosyvoice3/user/fine-grained/english-phoneme-web.wav`
- `data/outputs/cosyvoice3/user/streaming/long/direct.wav`
- `data/outputs/cosyvoice3/user/streaming/long/streamed.wav`

## 输入和脚本

- case 配置：`configs/voice-cloning/cosyvoice3-cases.yaml`
- 单条 runner：`scripts/run_cosyvoice.py`
- 批量 runner：`scripts/run_cosyvoice3_cases.py`
- 便捷入口：`scripts/clone_voice_cosy.js --model v3 --text '...'`
