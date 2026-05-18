# Whisper.cpp Observation

## 目的

这份文档是人工整理的 `whisper.cpp` 观察入口，用来把原始物料、人工参考文本和 `whisper-cli` 生成产物放到同一处查看

自动生成的机器产物只放在：

```text
data/outputs/whisper-cpp/{base,small}/
```

本轮主测中文 5 条；英文只跑 1 条 smoke test，用来确认通用英文表现，不作为当前中文 STT 选型主结论

## 安装和模型

CLI 全局安装：

```bash
brew install whisper-cpp
```

模型通过 Hugging Face cache 管理，没有复制到项目目录：

```bash
hf download ggerganov/whisper.cpp ggml-base.bin
hf download ggerganov/whisper.cpp ggml-small.bin
```

实测模型 snapshot：

```text
~/.cache/huggingface/hub/models--ggerganov--whisper.cpp/snapshots/5359861c739e955e79d9a303bcbc70fb988958b1/
```

注意：当前 `hf` 输出形如 `path=/.../ggml-base.bin`，wrapper 需要去掉 `path=` 前缀后再传给 `whisper-cli -m`

当前工程入口：

```bash
uv run ai-voice transcribe --engine whisper-cpp --model base data/input/zh-clean-001.wav
uv run ai-voice transcribe --engine whisper-cpp --model small data/input/zh-clean-001.wav
```

## 性能

5 条中文 + 1 条英文 smoke test：

```text
base: 约 11.3 秒
small: 约 27.6 秒
```

`whisper.cpp` 由 Homebrew 安装，默认启用了 Metal 后端，适合作为本机低依赖 CLI 对照组

## 中文样本

### zh-clean-001

原始物料：[wav](../input/zh-clean-001.wav)  
参考文本：[txt](../transcripts/zh-clean-001.txt)

```text
该网站根据雇员的反馈
```

base 输出：[txt](../outputs/whisper-cpp/base/zh-clean-001.txt) / [json](../outputs/whisper-cpp/base/zh-clean-001.json) / [srt](../outputs/whisper-cpp/base/zh-clean-001.srt)

```text
该网站根据公园的法序
```

small 输出：[txt](../outputs/whisper-cpp/small/zh-clean-001.txt) / [json](../outputs/whisper-cpp/small/zh-clean-001.json) / [srt](../outputs/whisper-cpp/small/zh-clean-001.srt)

```text
该网站根据雇员的反馈
```

观察：

- `base` 明显误识别，`雇员 / 反馈` 变成 `公园 / 法序`
- `small` 内容正确

### zh-clean-002

原始物料：[wav](../input/zh-clean-002.wav)  
参考文本：[txt](../transcripts/zh-clean-002.txt)

```text
谷歌不仅会以优厚薪酬招募顶尖人才
```

base 输出：[txt](../outputs/whisper-cpp/base/zh-clean-002.txt) / [json](../outputs/whisper-cpp/base/zh-clean-002.json) / [srt](../outputs/whisper-cpp/base/zh-clean-002.srt)

```text
古歌不僅會議,悠後,心愁招募頂尖人才。
```

small 输出：[txt](../outputs/whisper-cpp/small/zh-clean-002.txt) / [json](../outputs/whisper-cpp/small/zh-clean-002.json) / [srt](../outputs/whisper-cpp/small/zh-clean-002.srt)

```text
谷歌不仅会以优厚心愁招募顶尖人才
```

观察：

- `base` 出现繁简混杂和明显近音误识别
- `small` 保住了大部分文本，但 `薪酬` 仍误成 `心愁`

### zh-clean-003

原始物料：[wav](../input/zh-clean-003.wav)  
参考文本：[txt](../transcripts/zh-clean-003.txt)

```text
谷歌的福利待遇他家基本都有
```

base 输出：[txt](../outputs/whisper-cpp/base/zh-clean-003.txt) / [json](../outputs/whisper-cpp/base/zh-clean-003.json) / [srt](../outputs/whisper-cpp/base/zh-clean-003.srt)

```text
古歌的福利待遇,他家基本都有。
```

small 输出：[txt](../outputs/whisper-cpp/small/zh-clean-003.txt) / [json](../outputs/whisper-cpp/small/zh-clean-003.json) / [srt](../outputs/whisper-cpp/small/zh-clean-003.srt)

```text
谷歌的福利待遇 他家基本都有
```

观察：

- `base` 只错了 `谷歌 / 古歌`
- `small` 内容正确

### zh-clean-004

原始物料：[wav](../input/zh-clean-004.wav)  
参考文本：[txt](../transcripts/zh-clean-004.txt)

```text
其在村西旁花费万元建起一名叫清明堂的家庙
```

base 输出：[txt](../outputs/whisper-cpp/base/zh-clean-004.txt) / [json](../outputs/whisper-cpp/base/zh-clean-004.json) / [srt](../outputs/whisper-cpp/base/zh-clean-004.srt)

```text
其在春西旁 花肺外圓 建齐 以名叫 清明堂的家妙。
```

small 输出：[txt](../outputs/whisper-cpp/small/zh-clean-004.txt) / [json](../outputs/whisper-cpp/small/zh-clean-004.json) / [srt](../outputs/whisper-cpp/small/zh-clean-004.srt)

```text
其在春夕旁花费外园建起一名叫清明堂的家庙
```

观察：

- `base` 质量较差，繁简混杂、近音误识别和断句都明显
- `small` 与 `faster-whisper small` 表现接近，仍错在 `村西旁 / 万元`

### zh-clean-005

原始物料：[wav](../input/zh-clean-005.wav)  
参考文本：[txt](../transcripts/zh-clean-005.txt)

```text
有着较为丰富志愿服务经历的九零后吴雯的话
```

base 输出：[txt](../outputs/whisper-cpp/base/zh-clean-005.txt) / [json](../outputs/whisper-cpp/base/zh-clean-005.json) / [srt](../outputs/whisper-cpp/base/zh-clean-005.srt)

```text
有着教维丰富智源服务经历的九零后无闻的话
```

small 输出：[txt](../outputs/whisper-cpp/small/zh-clean-005.txt) / [json](../outputs/whisper-cpp/small/zh-clean-005.json) / [srt](../outputs/whisper-cpp/small/zh-clean-005.srt)

```text
有着较为丰富志愿服务经历的九零后文的画
```

观察：

- `base` 错词更多
- `small` 仍错在人名和末尾 `话 / 画`

## 英文 smoke test

### en-clean-001

原始物料：[wav](../input/en-clean-001.wav)  
参考文本：[txt](../transcripts/en-clean-001.txt)

```text
MISTER QUILTER IS THE APOSTLE OF THE MIDDLE CLASSES AND WE ARE GLAD TO WELCOME HIS GOSPEL
```

base 输出：[txt](../outputs/whisper-cpp/base/en-clean-001.txt) / [json](../outputs/whisper-cpp/base/en-clean-001.json) / [srt](../outputs/whisper-cpp/base/en-clean-001.srt)

```text
Mr. Quilter is the apostle of the middle classes, and we are glad to welcome his gospel.
```

small 输出：[txt](../outputs/whisper-cpp/small/en-clean-001.txt) / [json](../outputs/whisper-cpp/small/en-clean-001.json) / [srt](../outputs/whisper-cpp/small/en-clean-001.srt)

```text
Mr. Quilter is the Apostle of the Middle Classes, and we are glad to welcome his Gospel.
```

观察：

- 英文输出干净，和 `faster-whisper small` 表现接近
- 当前只跑 1 条英文，不做英文结论

## 初步观察

- `whisper.cpp base` 不适合作为当前中文主力，中文 CER 均值约 `0.338`
- `whisper.cpp small` 与 `faster-whisper small` 在当前样本上高度接近，中文 CER 均值约 `0.095`
- `SenseVoiceSmall` 仍是当前中文主线里最强的结果，中文 CER 均值约 `0.030`
- `whisper.cpp` 的价值不在当前中文准确率领先，而在低依赖、CLI 友好、本地离线、Metal 后端和部署简单
- 后续如果继续测 `whisper.cpp`，更值得测量化模型和长音频性能，而不是期待它在中文短样本上超过 SenseVoice

## 相关入口

- [测试物料清单](./materials-manifest.md)
- [whisper.cpp base 输出目录](../outputs/whisper-cpp/base/)
- [whisper.cpp small 输出目录](../outputs/whisper-cpp/small/)
- [SenseVoice 观察汇总](./sensevoice-observation.md)
- [faster-whisper 观察汇总](./faster-whisper-observation.md)
