import type { Verdict } from '@/data/verdict'

// 总览和各页「结论」用的选型表，数字来自 docs/stt-research.md、media-transcribe、postprocess、data/reports/tts-eval.md
export type Pick = { role: string; name: string; pros: string; cons: string; speed: string; memory: string; verdict: Verdict }
export type Point = { lead: string; text: string }

export const sttPicks: Pick[] = [
  { role: '默认', name: 'Qwen3-ASR 0.6B（MLX）', pros: '中英夹杂最准，静音不编字', cons: '同音人名偶尔错', speed: '100 条 19 秒', memory: '1.4 GB', verdict: 'best' },
  { role: '中文要更准', name: 'Fun-ASR-Nano', pros: '中文、英文错得最少', cons: '慢 5 倍，要装 torch，独立版没带', speed: '100 条 100 秒', memory: '6 GB', verdict: 'good' },
  { role: '要最快', name: 'SenseVoice INT8', pros: '最快最轻', cons: '中文错得多一些', speed: '100 条 11 秒', memory: '1.1 GB', verdict: 'ok' },
  { role: '不用', name: 'Whisper（Groq 托管）', pros: '不占本机', cons: '英文被翻成中文，静音编「请点赞订阅」，视频会漏句', speed: '托管', memory: '—', verdict: 'weak' },
]

export const vadPicks: Pick[] = [
  { role: '现在', name: 'onnx 版 VAD，按 1.5 秒停顿切', pros: '7 分钟切成 22 段，长度均匀', cons: '超过 25 秒的段要再切一刀', speed: '几乎不占时间', memory: '—', verdict: 'best' },
  { role: '不用', name: 'PyTorch 版 VAD', pros: '—', cons: '越往后越碎，7 分钟切成 71 段', speed: '—', memory: '—', verdict: 'weak' },
]

export const tidyPicks: Pick[] = [
  { role: '默认', name: 'Qwen3.5 4B + LoRA', pros: '收改口、排列举、去口头禅，不改意思', cons: '短改口有时不收，偶尔残留口头禅', speed: '一句约 1 秒', memory: '3.5 GB', verdict: 'best' },
  { role: '固定格式', name: '规则层', pros: '英文写法、数字、标点这类答案固定的，128 条全对', cons: '只管格式，不懂意思', speed: '一句 0.01 毫秒', memory: '—', verdict: 'best' },
  { role: '不用', name: '4B 原模型', pros: '快一成', cons: '啰嗦口语 24 条只过 16 条', speed: '一句约 0.9 秒', memory: '3.5 GB', verdict: 'ok' },
]

export const ttsPicks: Pick[] = [
  { role: '默认', name: 'Qwen3-TTS 1.7B', pros: '读得最准，长段落只错 2 个字', cons: '像参考声音 0.80，不是最像', speed: '比实时快 4 倍', memory: '10.9 GB', verdict: 'best' },
  { role: '要更像', name: 'VoxCPM2', pros: '像参考声音 0.82，普通句子 0 错', cons: '重复词会多说少说', speed: '比实时快 1.4 倍', memory: '9.9 GB', verdict: 'good' },
  { role: '内存紧', name: 'OmniVoice', pros: '普通句子 0 错，内存最小', cons: '长文本漏一大段', speed: '约等于实时', memory: '4.2 GB', verdict: 'ok' },
  { role: '暂不用', name: 'IndexTTS 2.5', pros: '出声时最像（0.84），能换情绪', cons: '长句常常生成几乎无声的音频', speed: '约等于实时', memory: '7.8 GB', verdict: 'weak' },
]

export const mediaPicks: Pick[] = [
  { role: '默认', name: '本机 Qwen3-ASR 0.6B', pros: '8 条视频没有漏句、没有编字幕', cons: 'Ctrl 听成「孔雀」这类同音错', speed: '7 分钟音频 9 秒', memory: '1.4 GB', verdict: 'best' },
  { role: '不用', name: 'Whisper large-v3（Groq）', pros: '英文词略准', cons: '3 条出大问题：漏一整步、漏快捷键、后半段变瑞典语', speed: '7 分钟音频 59 秒', memory: '托管', verdict: 'weak' },
  { role: '不用', name: 'Whisper turbo（Groq）', pros: '—', cons: '1 条漏了后面 7 个快捷键', speed: '7 分钟音频 76 秒', memory: '托管', verdict: 'weak' },
]

export const sttPoints: Point[] = [
  { lead: '日常用 Qwen', text: '中英夹杂最准、静音不编字，比 Nano 快 5 倍；你朗读体验下来也觉得它最好' },
  { lead: '中文要更准才换 Nano', text: '565 个字少错 7 个，但慢、占 6 GB、独立版没带' },
  { lead: 'Whisper 不用', text: '给了中文提示会把英文翻成中文，纯静音全部编出「请不吝点赞订阅」' },
  { lead: '英文差一两个词不算数', text: '分母只有 340 个词' },
]

export const mediaPoints: Point[] = [
  { lead: '直接用现有 stt', text: '传视频路径就行，不用为视频加功能，也不加 --tidy：Agent 要原话' },
  { lead: '速度够用', text: '轻负载约 50 倍速，一小时音频 77 秒；机器有重活时掉到 6–10 倍' },
  { lead: '真要上云选百炼', text: '约 0.79 元一小时音频，按量收费；没实测' },
]

export const tidyPoints: Point[] = [
  { lead: 'LoRA 修好的', text: '「他昨天，他昨天晚上加班」保留「晚上」，「三乘七等于多少」不再去回答' },
  { lead: '可以接受的', text: '短改口有时不收（「周三，不对，周四」原样保留），长口述 6 篇里 3 篇残留改口' },
  { lead: '长口述按句切块', text: '边说边整理，说完只等最后一块；重合度太低的块退回原文，不会改丢内容' },
  { lead: '不再试的', text: '9B、2B 及以下、整段一次处理、分段交给模型' },
]

export const ttsPoints: Point[] = [
  { lead: '日常克隆用 Qwen3-TTS 1.7B', text: '数字、多音字、中英夹杂、两百字长段落都读对，加载 3 秒' },
  { lead: 'IndexTTS 2.5 现在不能用', text: '五六十字以上常常没声音，8bit 坏 8 条、fp16 坏 5 条，是这个 MLX 移植版的问题' },
  { lead: '还没人工听', text: '这里只有「说没说对」和「像不像」的机器分，自然度和情绪要到逐条听里听' },
]
