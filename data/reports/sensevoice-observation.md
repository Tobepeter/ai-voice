# SenseVoice Observation

## 目的

这份文档是人工整理的 SenseVoice / FunASR 观察入口，用来把原始物料、人工参考文本和 `iic/SenseVoiceSmall` 生成产物放到同一处查看

自动生成的机器产物只放在：

```text
data/outputs/sensevoice/small/
```

本轮主测中文 5 条；英文只跑 1 条 smoke test，用来确认非中文输入的基础兼容性，不作为当前中文 STT 选型主结论

## 运行环境

引擎：

```text
FunASR AutoModel
```

模型：

```text
iic/SenseVoiceSmall
```

VAD：

```text
fsmn-vad
```

缓存位置：

```text
~/.cache/modelscope/hub/models/iic/SenseVoiceSmall
~/.cache/modelscope/hub/models/iic/speech_fsmn_vad_zh-cn-16k-common-pytorch
```

命令：

```bash
uv run ai-voice transcribe --engine sensevoice --model iic/SenseVoiceSmall \
  data/input/zh-clean-001.wav \
  data/input/zh-clean-002.wav \
  data/input/zh-clean-003.wav \
  data/input/zh-clean-004.wav \
  data/input/zh-clean-005.wav \
  data/input/en-clean-001.wav
```

首次运行下载 `SenseVoiceSmall` 约 893MB，另下载 VAD 模型。模型缓存完成后，本轮 6 条样本总耗时约 12 秒

## 中文样本

### zh-clean-001

原始物料：[wav](../input/zh-clean-001.wav)  
参考文本：[txt](../transcripts/zh-clean-001.txt)

```text
该网站根据雇员的反馈
```

SenseVoice 输出：[txt](../outputs/sensevoice/small/zh-clean-001.txt) / [json](../outputs/sensevoice/small/zh-clean-001.json) / [srt](../outputs/sensevoice/small/zh-clean-001.srt)

```text
该网站根据雇员的反馈。
```

观察：

- 识别内容正确，差异只有末尾标点
- 归一化后 CER 为 `0.000`

### zh-clean-002

原始物料：[wav](../input/zh-clean-002.wav)  
参考文本：[txt](../transcripts/zh-clean-002.txt)

```text
谷歌不仅会以优厚薪酬招募顶尖人才
```

SenseVoice 输出：[txt](../outputs/sensevoice/small/zh-clean-002.txt) / [json](../outputs/sensevoice/small/zh-clean-002.json) / [srt](../outputs/sensevoice/small/zh-clean-002.srt)

```text
谷歌不仅会以优厚薪酬招募顶尖人才。
```

观察：

- 识别内容正确，`薪酬` 没有被误成近音词
- 归一化后 CER 为 `0.000`

### zh-clean-003

原始物料：[wav](../input/zh-clean-003.wav)  
参考文本：[txt](../transcripts/zh-clean-003.txt)

```text
谷歌的福利待遇他家基本都有
```

SenseVoice 输出：[txt](../outputs/sensevoice/small/zh-clean-003.txt) / [json](../outputs/sensevoice/small/zh-clean-003.json) / [srt](../outputs/sensevoice/small/zh-clean-003.srt)

```text
谷歌的福利待遇，他家基本都有。
```

观察：

- 识别内容正确，自动补了逗号和句号
- 归一化后 CER 为 `0.000`

### zh-clean-004

原始物料：[wav](../input/zh-clean-004.wav)  
参考文本：[txt](../transcripts/zh-clean-004.txt)

```text
其在村西旁花费万元建起一名叫清明堂的家庙
```

SenseVoice 输出：[txt](../outputs/sensevoice/small/zh-clean-004.txt) / [json](../outputs/sensevoice/small/zh-clean-004.json) / [srt](../outputs/sensevoice/small/zh-clean-004.srt)

```text
其在村西旁花费万元，建起一名叫清明堂的家庙。
```

观察：

- 识别内容正确，避免了 `村西旁 / 万元 / 家庙` 这些词上的近音误识别
- 归一化后 CER 为 `0.000`

### zh-clean-005

原始物料：[wav](../input/zh-clean-005.wav)  
参考文本：[txt](../transcripts/zh-clean-005.txt)

```text
有着较为丰富志愿服务经历的九零后吴雯的话
```

SenseVoice 输出：[txt](../outputs/sensevoice/small/zh-clean-005.txt) / [json](../outputs/sensevoice/small/zh-clean-005.json) / [srt](../outputs/sensevoice/small/zh-clean-005.srt)

```text
有着较为丰富志愿服务经历的90后吴文的话。
```

观察：

- `九零后` 被标准化成 `90后`，这个更像 ITN 数字归一化，不一定是坏结果
- `吴雯` 被识别成 `吴文`，属于真实错字
- 归一化后 CER 为 `0.150`

## 英文 smoke test

### en-clean-001

原始物料：[wav](../input/en-clean-001.wav)  
参考文本：[txt](../transcripts/en-clean-001.txt)

```text
MISTER QUILTER IS THE APOSTLE OF THE MIDDLE CLASSES AND WE ARE GLAD TO WELCOME HIS GOSPEL
```

SenseVoice 输出：[txt](../outputs/sensevoice/small/en-clean-001.txt) / [json](../outputs/sensevoice/small/en-clean-001.json) / [srt](../outputs/sensevoice/small/en-clean-001.srt)

```text
Mr. Quiler is the apostle of the middle classes, and we are glad to welcome his gospel.😊
```

观察：

- 英文可识别，但 `QUILTER` 少了 `t`
- 输出带了一个 emoji，说明 SenseVoice 的 rich output / 情绪符号后处理对英文 smoke test 不一定干净
- 当前项目主线是中文 STT，英文后续如要认真评估，应单独设英文基线和后处理规则

## 初步观察

- 在当前 5 条干净中文读稿样本上，`SenseVoiceSmall` 的中文识别明显强于本轮已跑的 `faster-whisper small / medium`
- 归一化 CER 均值：`SenseVoiceSmall = 0.030`，`faster-whisper small = 0.095`，`faster-whisper medium = 0.115`
- SenseVoice 自动补标点和 ITN 更积极，例如 `90后`
- 目前 SenseVoice 适合作为下一轮中文专项主候选，但还需要更多真实中文样本验证，包括口语、噪声、长音频、多人和领域词
- 当前 SenseVoice 产物只有整段时间戳，尚未做词级或句段级强化时间戳

## 相关入口

- [测试物料清单](./materials-manifest.md)
- [SenseVoice 输出目录](../outputs/sensevoice/small/)
- [faster-whisper 观察汇总](./faster-whisper-observation.md)
- [faster-whisper 模型比较](./faster-whisper-model-comparison.md)
- [探索路线图](../../.temp/tasks/ai-voice/docs/exploration-map.md)
