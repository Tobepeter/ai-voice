# CosyVoice Smoke

## Case 1 ref10s -> zh-basic

输入：参考声音 [ref10s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.wav)，参考文本 [ref10s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref10s.txt)，目标文本 [zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)

输出：生成声音 [zh-basic.ref10s.wav](../../outputs/cosyvoice/aishell3-SSB0005/zh-basic.ref10s.wav)，元数据 [zh-basic.ref10s.json](../../outputs/cosyvoice/aishell3-SSB0005/zh-basic.ref10s.json)

回转：文本 [zh-basic.ref10s.txt](../../outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref10s.txt)，JSON [zh-basic.ref10s.json](../../outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref10s.json)，SRT [zh-basic.ref10s.srt](../../outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref10s.srt)

结果：`text_frontend=true`，生成 `13.28s`，加载 `27.501s`，生成 `17.383s`，回转文本完整

## Case 2 ref30s -> zh-basic

输入：参考声音 [ref30s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref30s.wav)，参考文本 [ref30s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref30s.txt)，目标文本 [zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)

结果：失败，`AssertionError: do not support extract speech token for audio longer than 30s`

解释：`ref30s.wav` 实际时长 `31.64s`，超过 CosyVoice2 zero-shot 参考音频限制

## Case 3 ref27s -> zh-basic

输入：参考声音 [ref27s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref27s.wav)，参考文本 [ref27s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref27s.txt)，目标文本 [zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)

输出：生成声音 [zh-basic.ref27s.wav](../../outputs/cosyvoice/aishell3-SSB0005/zh-basic.ref27s.wav)，元数据 [zh-basic.ref27s.json](../../outputs/cosyvoice/aishell3-SSB0005/zh-basic.ref27s.json)

回转：文本 [zh-basic.ref27s.txt](../../outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref27s.txt)，JSON [zh-basic.ref27s.json](../../outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref27s.json)，SRT [zh-basic.ref27s.srt](../../outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref27s.srt)

结果：`text_frontend=true`，生成 `6.88s`，生成耗时 `19.429s`，回转文本不完整

## Case 4 ref27s -> zh-basic no-text-frontend

输入：参考声音 [ref27s.wav](../../input/voice-cloning/refs/aishell3-SSB0005/ref27s.wav)，参考文本 [ref27s.txt](../../input/voice-cloning/refs/aishell3-SSB0005/ref27s.txt)，目标文本 [zh-basic.txt](../../input/voice-cloning/texts/zh-basic.txt)

输出：生成声音 [zh-basic.ref27s.no-text-frontend.wav](../../outputs/cosyvoice/aishell3-SSB0005/zh-basic.ref27s.no-text-frontend.wav)，元数据 [zh-basic.ref27s.no-text-frontend.json](../../outputs/cosyvoice/aishell3-SSB0005/zh-basic.ref27s.no-text-frontend.json)

回转：文本 [zh-basic.ref27s.no-text-frontend.txt](../../outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref27s.no-text-frontend.txt)，JSON [zh-basic.ref27s.no-text-frontend.json](../../outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref27s.no-text-frontend.json)，SRT [zh-basic.ref27s.no-text-frontend.srt](../../outputs/voice-cloning-validation/sensevoice/cosyvoice/aishell3-SSB0005/sensevoice/small/zh-basic.ref27s.no-text-frontend.srt)

结果：`text_frontend=false`，生成 `9.68s`，生成耗时 `21.808s`，回转文本完整，当前较长参考音频 baseline 优先用这个
