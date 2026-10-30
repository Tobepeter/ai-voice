# Voice Cloning Reports

## 阅读入口

- [cosyvoice-materials.md](./cosyvoice-materials.md)：看原始参考声音、参考文本和目标文本
- [cosyvoice-smoke.md](./cosyvoice-smoke.md)：看每个 smoke case 的输入、输出和回转识别
- [cosyvoice-benchmark.md](./cosyvoice-benchmark.md)：看加载模型、注册声音、批量克隆耗时
- [cosyvoice3/README.md](./cosyvoice3/README.md)：看 CosyVoice3 zero-shot、cross-lingual、multilingual、instruct 和 fine-grained control 分组测试
- [cosyvoice3/streaming.md](./cosyvoice3/streaming.md)：看 CosyVoice3 direct vs streaming 长文本时间线对照
- [qwen3-tts-smoke.md](./qwen3-tts-smoke.md)：看 Qwen3-TTS 0.6B / 1.7B 的公共参考声音和用户声音 smoke test
- [qwen3-tts-voice-design.md](./qwen3-tts-voice-design.md)：看 Qwen3-TTS VoiceDesign 文字描述生成原创角色声音的 audition
- [user.md](./user.md)：用户自录声音的格式转换、自动参考文本、生成结果和回转验收

## 当前结论

```text
CosyVoice2-0.5B 在当前机器上可用 CPU 跑通 zero-shot voice cloning
当前 smoke 不是 MPS/GPU 加速路线
参考音频必须 <= 30s，ref30s 实际 31.64s 所以不可直接用
批量方式应加载一次模型，再 add_zero_shot_spk 注册参考声音，然后循环目标文本生成
Qwen3-TTS 0.6B / 1.7B 已用 Hugging Face cache 跑通公共 ref10s 和 user tobe-voice
Qwen3-TTS 当前可靠路线是 CPU + float32；MPS + float16 第一轮出现 nan/inf 生成错误
CosyVoice3 base 0.5B 已跑通 57 条分组样例，覆盖 zero-shot、cross-lingual、multilingual、instruct 和 fine-grained control；其中官方 9 种常见语言、源码推荐的 26 条 instruct prompt、18 条 fine-grained token / 发音修补样例已全量覆盖
CosyVoice3 streaming 长文本样例已跑通；当前 CPU 路线首包更早，但后续 chunk 产出慢于播放速度，不适合作为实时播放体验基线
Qwen3-TTS VoiceDesign 已跑通 6 个原创角色 audition 和 5 个通用口播 / 电影解说 audition，适合作为后续动漫角色或短视频旁白声线设计的第一候选
```

## 关键文件

- 运行脚本：[run_cosyvoice.py](../../../scripts/run_cosyvoice.py)
- Qwen3-TTS 运行脚本：[run_qwen3_tts.py](../../../scripts/run_qwen3_tts.py)
- Qwen3-TTS VoiceDesign 脚本：[run_qwen3_voice_design.py](../../../scripts/run_qwen3_voice_design.py)
- CosyVoice 便捷入口：[clone_voice_cosy.js](../../../scripts/clone_voice_cosy.js)
- Qwen3-TTS 便捷入口：[clone_voice_qwen.js](../../../scripts/clone_voice_qwen.js)
- benchmark 脚本：[benchmark_cosyvoice.py](../../../scripts/benchmark_cosyvoice.py)
- CosyVoice3 batch 脚本：[run_cosyvoice3_cases.py](../../../scripts/run_cosyvoice3_cases.py)
- CosyVoice3 case 配置：[cosyvoice3-cases.yaml](../../../configs/voice-cloning/cosyvoice3-cases.yaml)
- benchmark 原始 JSON：`data/reports/voice-cloning/cosyvoice-benchmark.json`
