# CosyVoice3 Multilingual

## 覆盖范围

官方 CosyVoice3 口径支持 `9` 种常见语言：中文、英文、日文、韩文、德文、西文、法文、意文、俄文

本轮全部使用用户参考声音：

```text
data/input/voice-cloning/refs/user/tobe-voice.wav
```

生成音频目录：

```text
data/outputs/cosyvoice3/user/multilingual/
```

SenseVoice 回转文本目录：

```text
data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/
```

注意：SenseVoice 回转对德文、西文、法文、意文、俄文的结果明显不稳定，这只能作为“是否有声音内容”的辅助观察，不能直接代表 CosyVoice3 的实际发音质量

## Cases

### 中文

- 生成音频：[zh.wav](../../../../data/outputs/cosyvoice3/user/multilingual/zh.wav)
- 运行元数据：`data/outputs/cosyvoice3/user/multilingual/zh.json`
- SenseVoice 回转：[zh.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/zh.txt)
- 耗时：加载 `6.915s`，生成 `9.931s`，输出 `3.28s`

回转文本：

```text
这是一个多语言声音克隆测试的中文样例。
```

人工听感：待补

### 英文

- 生成音频：[en.wav](../../../../data/outputs/cosyvoice3/user/multilingual/en.wav)
- 运行元数据：`data/outputs/cosyvoice3/user/multilingual/en.json`
- SenseVoice 回转：[en.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/en.txt)
- 耗时：加载 `4.628s`，生成 `10.531s`，输出 `3.96s`

回转文本：

```text
This is an English sample for multilingual voice cloning.
```

人工听感：待补

### 日文

- 生成音频：[ja.wav](../../../../data/outputs/cosyvoice3/user/multilingual/ja.wav)
- 运行元数据：`data/outputs/cosyvoice3/user/multilingual/ja.json`
- SenseVoice 回转：[ja.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/ja.txt)
- 耗时：加载 `4.477s`，生成 `10.142s`，输出 `3.08s`

回转文本：

```text
これは多言語音声クローニングのテストです。
```

人工听感：待补；官方示例提示日文建议用片假名输入，本轮按这个原则处理

### 韩文

- 生成音频：[ko.wav](../../../../data/outputs/cosyvoice3/user/multilingual/ko.wav)
- 运行元数据：`data/outputs/cosyvoice3/user/multilingual/ko.json`
- SenseVoice 回转：[ko.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/ko.txt)
- 耗时：加载 `4.614s`，生成 `9.597s`，输出 `2.52s`

回转文本：

```text
이것 은 다국어 음성 복제 테스트 입니다.
```

人工听感：待补

### 德文

- 生成音频：[de.wav](../../../../data/outputs/cosyvoice3/user/multilingual/de.wav)
- 运行元数据：`data/outputs/cosyvoice3/user/multilingual/de.json`
- SenseVoice 回转：[de.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/de.txt)
- 耗时：加载 `4.773s`，生成 `11.218s`，输出 `3.76s`

回转文本：

```text
This is the endroidia test that's for mesh Parris voice cloning.
```

人工听感：待补；回转文本明显不可靠

### 西文

- 生成音频：[es.wav](../../../../data/outputs/cosyvoice3/user/multilingual/es.wav)
- 运行元数据：`data/outputs/cosyvoice3/user/multilingual/es.json`
- SenseVoice 回转：[es.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/es.txt)
- 耗时：加载 `4.517s`，生成 `11.580s`，输出 `3.76s`

回转文本：

```text
Ea Paraion devo multilingual.
```

人工听感：待补；回转文本明显不可靠

### 法文

- 生成音频：[fr.wav](../../../../data/outputs/cosyvoice3/user/multilingual/fr.wav)
- 运行元数据：`data/outputs/cosyvoice3/user/multilingual/fr.json`
- SenseVoice 回转：[fr.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/fr.txt)
- 耗时：加载 `4.592s`，生成 `14.143s`，输出 `3.60s`

回转文本：

```text
So see a of concept prochage v multi language.
```

人工听感：待补；回转文本明显不可靠

### 意文

- 生成音频：[it.wav](../../../../data/outputs/cosyvoice3/user/multilingual/it.wav)
- 运行元数据：`data/outputs/cosyvoice3/user/multilingual/it.json`
- SenseVoice 回转：[it.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/it.txt)
- 耗时：加载 `4.729s`，生成 `27.180s`，输出 `5.28s`

回转文本：

```text
クスト4ンテスてインニタリアのペラクロナチオネォカーレムーティリング。
```

人工听感：待补；回转文本明显不可靠

### 俄文

- 生成音频：[ru.wav](../../../../data/outputs/cosyvoice3/user/multilingual/ru.wav)
- 运行元数据：`data/outputs/cosyvoice3/user/multilingual/ru.json`
- SenseVoice 回转：[ru.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/ru.txt)
- 耗时：加载 `5.910s`，生成 `34.334s`，输出 `3.92s`

回转文本：

```text
At.
```

人工听感：待补；回转文本明显不可靠
