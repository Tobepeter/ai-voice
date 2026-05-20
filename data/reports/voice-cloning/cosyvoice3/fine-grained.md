# CosyVoice3 fine-grained

## 说明

本页是手写观察入口，不是机器自动报告。参考声音统一使用 [tobe-voice.wav](../../../../data/input/voice-cloning/refs/user/tobe-voice.wav)，参考文本使用 [tobe-voice.auto.txt](../../../../data/input/voice-cloning/refs/user/tobe-voice.auto.txt)。生成音频在 `data/outputs/cosyvoice3/user/fine-grained/`，SenseVoice 回读在 `data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/`

这组测试覆盖 CosyVoice3 tokenizer 里实际注册的主要文本内控制 token。英文 CMU phoneme 和中文拼音 token 数量很多，本轮不逐个穷举，而是用代表句测试“发音修补”能力

## 停顿和强调

### breath

- 输入：`[breath]因为他们那一辈人[breath]在乡里面住得要习惯一点，[breath]邻居都很熟悉。[breath]`
- 产物：[breath.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/breath.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/breath.json`
- 回读：[breath.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/breath.txt)：`因为他们那一辈人在乡里面住的要习惯一点，邻居都很熟悉。`
- 观察点：听 `[breath]` 位置是否有真实换气或自然停顿，而不是只把节奏切开

### quick-breath

- 输入：`我刚才快速看了一下结果，[quick_breath]这个样例主要测试短促换气是否明显。`
- 产物：[quick-breath.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/quick-breath.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/quick-breath.json`
- 回读：[quick-breath.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/quick-breath.txt)：`我刚才快速看了一下，结果，这个样例主要测试短促换气是否明显。`
- 观察点：短促换气如果有效，应该比 `[breath]` 更轻、更短

### strong

- 输入：`这个功能的重点是<strong>声音相似度</strong>，其次才是生成速度。`
- 产物：[strong.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/strong.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/strong.json`
- 回读：[strong.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/strong.txt)：`这个功能的重点是声音相似度，其次才是生成速度。`
- 观察点：听“声音相似度”是否有更强重音或更明确的语气突出

## 笑声和语气

### laughter-token

- 输入：`这个测试听起来有点好笑，[laughter]但我们还是要认真判断自然度。`
- 产物：[laughter-token.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/laughter-token.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/laughter-token.json`
- 回读：[laughter-token.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/laughter-token.txt)：`这个测试听起来有点好笑，但我们还是要认真判断自然度。`
- 观察点：听 `[laughter]` 附近是否有插入笑声，还是只改变了语气

### laughter-span

- 输入：`<laughter>我刚才差点被这个结果逗笑了</laughter>，不过我们还是继续测试。`
- 产物：[laughter-span.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/laughter-span.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/laughter-span.json`
- 回读：[laughter-span.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/laughter-span.txt)：`我刚才差点被这个结果逗笑了，不过我们还是继续测试。`
- 观察点：span 写法理论上控制一段“带笑说话”，需要和单点 `[laughter]` 对比听

### sigh

- 输入：`这个问题反复出现，[sigh]所以我们需要把测试范围记录清楚。`
- 产物：[sigh.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/sigh.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/sigh.json`
- 回读：[sigh.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/sigh.txt)：`这个问题反复出现，所以我们需要把测试范围记录清楚。`
- 观察点：听 `[sigh]` 处是否有叹气，或者只是普通停顿

### mn

- 输入：`我先确认一下，[mn]这个方案可以作为一个语气停顿的测试。`
- 产物：[mn.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/mn.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/mn.json`
- 回读：[mn.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/mn.txt)：`我先确认一下这个方案可以作为一个语气停顿的测试。`
- 观察点：`[mn]` 更像鼻音/语气填充，可能不如笑声、咳嗽明显

## 非语言声音

### cough

- 输入：`这是一段带咳嗽标记的语音测试，[cough]请观察它会不会插入自然的咳嗽声。`
- 产物：[cough.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/cough.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/cough.json`
- 回读：[cough.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/cough.txt)：`这是一段带咳嗽标记的语音测试，请观察它会不会插入自然的咳嗽声。`
- 观察点：咳嗽如果明显，SenseVoice 通常不会转成文字，但听感会很直观

### noise

- 输入：`这个样例会测试非语言噪声，[noise]看看它对整体可懂度有没有影响。`
- 产物：[noise.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/noise.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/noise.json`
- 回读：[noise.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/noise.txt)：`这个样例会测试非语言噪声，看看它对整体可懂度有没有影响。`
- 观察点：听 `[noise]` 是否产生噪声或口语杂音，同时确认有没有破坏可懂度

### vocalized-noise

- 输入：`我需要想一下，[vocalized-noise]这个标记更像语气填充音。`
- 产物：[vocalized-noise.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/vocalized-noise.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/vocalized-noise.json`
- 回读：[vocalized-noise.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/vocalized-noise.txt)：`我需要想一下wab这个标记更像语气填充音。`
- 观察点：回读出现 `wab`，说明这个非语言标记可能被 ASR 当成了可听音节，值得重点听

### lipsmack

- 输入：`[lipsmack]我们现在测试嘴唇轻响或者口腔动作是否能被生成出来。`
- 产物：[lipsmack.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/lipsmack.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/lipsmack.json`
- 回读：[lipsmack.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/lipsmack.txt)：`我们现在测试嘴唇清响或者口腔动作是否能被生成出来。`
- 观察点：这个 token 可能很细微，需要用耳机听开头是否有嘴唇轻响

### hissing

- 输入：`这个标记用于测试细微气声，[hissing]听感上可能会比较微弱。`
- 产物：[hissing.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/hissing.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/hissing.json`
- 回读：[hissing.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/hissing.txt)：`这个标记用于测试细微器声，听感上可能会比较微弱。`
- 观察点：听是否有气声；回读把“气声”识别成“器声”，可能只是 ASR 误差

### clucking

- 输入：`[clucking]这个样例测试轻微的口腔声是否能稳定出现。`
- 产物：[clucking.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/clucking.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/clucking.json`
- 回读：[clucking.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/clucking.txt)：`这个样例测试轻微的口腔声是否能稳定出现。`
- 观察点：听开头是否有舌/口腔轻响

### accent

- 输入：`这个样例测试口音标记，[accent]观察它是否会改变发音色彩。`
- 产物：[accent.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/accent.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/accent.json`
- 回读：[accent.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/accent.txt)：`这个样例测试口音标记，观察它是否会改变发音色彩。`
- 观察点：`[accent]` 语义不如具体方言 instruct 明确，听感可能不稳定

## 发音修补

### pinyin-hotfix

- 输入：`高管也通过电话、短信、微信等方式对报道[j][ǐ]予好评。`
- 产物：[pinyin-hotfix.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/pinyin-hotfix.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/pinyin-hotfix.json`
- 回读：[pinyin-hotfix.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/pinyin-hotfix.txt)：`高管也通过电话、短信、微信等方式对报道给予好评。`
- 观察点：官方示例同类写法，重点听“予”是否读成 `jǐ`

### pinyin-zhong

- 输入：`这次要把重[zh][òng]要这个词读准确，不要读成重复的重。`
- 产物：[pinyin-zhong.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/pinyin-zhong.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/pinyin-zhong.json`
- 回读：[pinyin-zhong.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/pinyin-zhong.txt)：`这是要把重重，要这个词读准确，不要读成重复的重。`
- 观察点：这个样例回读不理想，可能是拼音 token 和原字上下文组合方式不够稳定，需要人工听是否实际读准

### pinyin-xing

- 输入：`这个模型的行[x][íng]为需要继续观察，尤其是发音修补是否稳定。`
- 产物：[pinyin-xing.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/pinyin-xing.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/pinyin-xing.json`
- 回读：[pinyin-xing.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/pinyin-xing.txt)：`这个模型的行形为需要继续观察，尤其是发音修补是否稳定。`
- 观察点：回读显示“行形为”，说明这类修补需要继续找更稳的写法

### english-phoneme-web

- 输入：`Please pronounce Web as [W][EH1][B], then continue with local voice cloning tests.`
- 产物：[english-phoneme-web.wav](../../../../data/outputs/cosyvoice3/user/fine-grained/english-phoneme-web.wav)，元数据：`data/outputs/cosyvoice3/user/fine-grained/english-phoneme-web.json`
- 回读：[english-phoneme-web.txt](../../../../data/outputs/voice-cloning-validation/sensevoice/cosyvoice3/user/sensevoice/small/english-phoneme-web.txt)：`Please pronounce We as web. Then continue with local voice cloning tests.`
- 观察点：英文 CMU phoneme 已能跑通，但这个句式让回读产生了 `We as web`，后续需要用更短句专测英文发音修补

## 小结

18 条 fine-grained 样例全部生成成功，并完成 SenseVoice 回读。稳定性上，停顿、强调、笑声、咳嗽、噪声类 token 更适合直接人工听感判断；拼音/音素修补能跑通，但 `pinyin-zhong`、`pinyin-xing`、`english-phoneme-web` 的回读结果说明写法还需要继续打磨，不能只看“生成成功”
