# Faster Whisper Observation

## 目的

这份文档是人工整理的观察入口，用来把原始物料、人工参考文本和 `faster-whisper` 的 `base` / `small` 生成产物放到同一处查看

自动生成的机器产物只放在：

```text
data/outputs/faster-whisper/{base,small}/
```

不再自动生成逐条 markdown report

## 中文样本

### zh-clean-001

原始物料：[wav](../input/zh-clean-001.wav)  
参考文本：[txt](../transcripts/zh-clean-001.txt)

```text
该网站根据雇员的反馈
```

base 输出：[txt](../outputs/faster-whisper/base/zh-clean-001.txt) / [json](../outputs/faster-whisper/base/zh-clean-001.json) / [srt](../outputs/faster-whisper/base/zh-clean-001.srt)

```text
该网站根据顾原的法序
```

small 输出：[txt](../outputs/faster-whisper/small/zh-clean-001.txt) / [json](../outputs/faster-whisper/small/zh-clean-001.json) / [srt](../outputs/faster-whisper/small/zh-clean-001.srt)

```text
该网站根据雇员的反馈
```

### zh-clean-002

原始物料：[wav](../input/zh-clean-002.wav)  
参考文本：[txt](../transcripts/zh-clean-002.txt)

```text
谷歌不仅会以优厚薪酬招募顶尖人才
```

base 输出：[txt](../outputs/faster-whisper/base/zh-clean-002.txt) / [json](../outputs/faster-whisper/base/zh-clean-002.json) / [srt](../outputs/faster-whisper/base/zh-clean-002.srt)

```text
古歌不僅會以優厚 心愁招募頂尖人才
```

small 输出：[txt](../outputs/faster-whisper/small/zh-clean-002.txt) / [json](../outputs/faster-whisper/small/zh-clean-002.json) / [srt](../outputs/faster-whisper/small/zh-clean-002.srt)

```text
谷歌不仅会以优厚、心愁、招募顶尖人才
```

### zh-clean-003

原始物料：[wav](../input/zh-clean-003.wav)  
参考文本：[txt](../transcripts/zh-clean-003.txt)

```text
谷歌的福利待遇他家基本都有
```

base 输出：[txt](../outputs/faster-whisper/base/zh-clean-003.txt) / [json](../outputs/faster-whisper/base/zh-clean-003.json) / [srt](../outputs/faster-whisper/base/zh-clean-003.srt)

```text
古歌的福利待遇,他家基本都有。
```

small 输出：[txt](../outputs/faster-whisper/small/zh-clean-003.txt) / [json](../outputs/faster-whisper/small/zh-clean-003.json) / [srt](../outputs/faster-whisper/small/zh-clean-003.srt)

```text
谷歌的福利待遇 他家基本都有
```

### zh-clean-004

原始物料：[wav](../input/zh-clean-004.wav)  
参考文本：[txt](../transcripts/zh-clean-004.txt)

```text
其在村西旁花费万元建起一名叫清明堂的家庙
```

base 输出：[txt](../outputs/faster-whisper/base/zh-clean-004.txt) / [json](../outputs/faster-whisper/base/zh-clean-004.json) / [srt](../outputs/faster-whisper/base/zh-clean-004.srt)

```text
其在春西旁花肺外園建棋以名叫青明堂的加妙。
```

small 输出：[txt](../outputs/faster-whisper/small/zh-clean-004.txt) / [json](../outputs/faster-whisper/small/zh-clean-004.json) / [srt](../outputs/faster-whisper/small/zh-clean-004.srt)

```text
其在春夕旁花费外园建起一名叫清明堂的家庙
```

### zh-clean-005

原始物料：[wav](../input/zh-clean-005.wav)  
参考文本：[txt](../transcripts/zh-clean-005.txt)

```text
有着较为丰富志愿服务经历的九零后吴雯的话
```

base 输出：[txt](../outputs/faster-whisper/base/zh-clean-005.txt) / [json](../outputs/faster-whisper/base/zh-clean-005.json) / [srt](../outputs/faster-whisper/base/zh-clean-005.srt)

```text
有着教维丰富,志愿服务经历的九零后,无闻的话。
```

small 输出：[txt](../outputs/faster-whisper/small/zh-clean-005.txt) / [json](../outputs/faster-whisper/small/zh-clean-005.json) / [srt](../outputs/faster-whisper/small/zh-clean-005.srt)

```text
有着较为丰富志愿服务经历的九零后文的画
```

## 英文样本

### en-clean-001

原始物料：[wav](../input/en-clean-001.wav)  
参考文本：[txt](../transcripts/en-clean-001.txt)

```text
MISTER QUILTER IS THE APOSTLE OF THE MIDDLE CLASSES AND WE ARE GLAD TO WELCOME HIS GOSPEL
```

base 输出：[txt](../outputs/faster-whisper/base/en-clean-001.txt) / [json](../outputs/faster-whisper/base/en-clean-001.json) / [srt](../outputs/faster-whisper/base/en-clean-001.srt)

```text
Mr. Quilter is the apostle of the middle classes, and we are glad to welcome his gospel.
```

small 输出：[txt](../outputs/faster-whisper/small/en-clean-001.txt) / [json](../outputs/faster-whisper/small/en-clean-001.json) / [srt](../outputs/faster-whisper/small/en-clean-001.srt)

```text
Mr. Quilter is the Apostle of the Middle Classes, and we are glad to welcome his Gospel.
```

### en-clean-002

原始物料：[wav](../input/en-clean-002.wav)  
参考文本：[txt](../transcripts/en-clean-002.txt)

```text
NOR IS MISTER QUILTER'S MANNER LESS INTERESTING THAN HIS MATTER
```

base 输出：[txt](../outputs/faster-whisper/base/en-clean-002.txt) / [json](../outputs/faster-whisper/base/en-clean-002.json) / [srt](../outputs/faster-whisper/base/en-clean-002.srt)

```text
Nor is Mr. Quilter's manner less interesting than his matter.
```

small 输出：[txt](../outputs/faster-whisper/small/en-clean-002.txt) / [json](../outputs/faster-whisper/small/en-clean-002.json) / [srt](../outputs/faster-whisper/small/en-clean-002.srt)

```text
Nor is Mr. Quilter's manner less interesting than his matter.
```

### en-clean-003

原始物料：[wav](../input/en-clean-003.wav)  
参考文本：[txt](../transcripts/en-clean-003.txt)

```text
HE TELLS US THAT AT THIS FESTIVE SEASON OF THE YEAR WITH CHRISTMAS AND ROAST BEEF LOOMING BEFORE US SIMILES DRAWN FROM EATING AND ITS RESULTS OCCUR MOST READILY TO THE MIND
```

base 输出：[txt](../outputs/faster-whisper/base/en-clean-003.txt) / [json](../outputs/faster-whisper/base/en-clean-003.json) / [srt](../outputs/faster-whisper/base/en-clean-003.srt)

```text
He tells us that at this festive season of the year, with Christmas and roast beef looming before us, similarly is drawn from eating and its results occur most readily to the mind.
```

small 输出：[txt](../outputs/faster-whisper/small/en-clean-003.txt) / [json](../outputs/faster-whisper/small/en-clean-003.json) / [srt](../outputs/faster-whisper/small/en-clean-003.srt)

```text
He tells us that at this festive season of the year, with Christmas and roast beef looming before us, symbolies drawn from eating and its results occur most readily to the mind.
```

## 初步观察

- `small` 的中文整体明显好于 `base`，但不是完全可靠，`zh-clean-005` 仍有明显错词
- `base` 的中文错词、繁简混杂和近音误识别更明显
- 英文样本里两者差距不大，主要差异在大小写、标点和个别词
- 这份文档只用于人工观察，不是正式 benchmark；正式指标应该由后续独立 summary 工具统一计算

## 相关入口

- [测试物料清单](./materials-manifest.md)
- [base 输出目录](../outputs/faster-whisper/base/)
- [small 输出目录](../outputs/faster-whisper/small/)
- [任务内首轮总结](../../.temp/tasks/ai-voice/docs/faster-whisper-first-run.md)
