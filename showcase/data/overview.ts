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
  { role: '默认', name: 'Qwen3-TTS 1.7B', pros: '读得最准，长段落只错 2 个字', cons: '不是最像（0.80），参考录音有底噪时掉到 0.72', speed: '比实时快 4 倍', memory: '10.9 GB', verdict: 'best' },
  { role: '要更像', name: 'VoxCPM2', pros: '最像参考声音（0.82），参考录音有底噪也不掉', cons: '重复词会多说少说', speed: '比实时快 1.4 倍', memory: '9.9 GB', verdict: 'good' },
  { role: '内存紧', name: 'OmniVoice', pros: '普通句子 0 错，内存最小', cons: '长文本漏一大段', speed: '约等于实时', memory: '4.2 GB', verdict: 'ok' },
  {
    role: '想训练专属模型',
    name: 'GPT-SoVITS v2ProPlus',
    pros: '1 分钟录音训练后像参考 0.87、字全对',
    cons: '不训练只有 0.79；训练要带文字稿的录音，Mac 只能用 CPU 训约 23 分钟，训完也没超过不训练的 VoxCPM2',
    speed: '约实时的 2.3 倍（CPU）',
    memory: '—',
    verdict: 'ok',
  },
  { role: '暂不用', name: 'IndexTTS 2.5', pros: '出声时最像（0.84），能换情绪', cons: '长句常常生成几乎无声的音频', speed: '约等于实时', memory: '7.8 GB', verdict: 'weak' },
]

export const mediaPicks: Pick[] = [
  { role: '默认', name: '本机 Qwen3-ASR 0.6B', pros: '8 条视频没有漏句、没有编字幕', cons: 'Ctrl 听成「孔雀」这类同音错', speed: '7 分钟音频 9 秒', memory: '1.4 GB', verdict: 'best' },
  { role: '不用', name: 'Whisper large-v3（Groq）', pros: '英文词略准', cons: '3 条出大问题：漏一整步、漏快捷键、后半段变瑞典语', speed: '7 分钟音频 59 秒', memory: '托管', verdict: 'weak' },
  { role: '不用', name: 'Whisper turbo（Groq）', pros: '—', cons: '1 条漏了后面 7 个快捷键', speed: '7 分钟音频 76 秒', memory: '托管', verdict: 'weak' },
]

export const sttPoints: Point[] = [
  { lead: '建议换 1.7B', text: '你的 101 条录音里 17 句更好、7 句更差；多占 1.4 GB，慢两到五成' },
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
  { lead: '参考录音录 10 秒左右就够', text: '3 秒明显不像，到 10 秒三家都在 0.84–0.89；再长只有 VoxCPM2 还在涨，OmniVoice 超过 20 秒会读乱' },
  { lead: '训练专属声线暂时不值得', text: 'GPT-SoVITS 用 1 分钟录音训练，相似度从 0.79 涨到 0.87，但 VoxCPM2 不训练、同样给 10 秒参考就有 0.89' },
  {
    lead: '不想用自己的声音就用现成的',
    text: '配音演员录音、影视片段，或 Qwen3-TTS 按描述设计一段存下来当参考再克隆；46 个短视频、搞笑、播报、角色、情绪声基本都读对，短视频风格的设计声 Qwen3-TTS 最像（0.91）。带情绪或有背景的参考 VoxCPM2 更像（0.78 / 0.82 对 0.74 / 0.73），童声 Qwen3-TTS 不像',
  },
  { lead: '参考录音不干净就用 VoxCPM2', text: '换成网上真实录音当参考（CV3-Eval），三家字都说对，Qwen3-TTS 相似度掉到 0.72，VoxCPM2 还有 0.80' },
  { lead: 'IndexTTS 2.5 现在不能用', text: '五六十字以上常常没声音，8bit 坏 8 条、fp16 坏 5 条，是这个 MLX 移植版的问题' },
  { lead: '还没人工听', text: '这里只有「说没说对」和「像不像」的机器分，自然度和情绪要到逐条听里听' },
]

// 口语整理试过的模型：早期把 42 条通用短句直接交给模型（没有切块、规则、兜底），数字抄自 data/reports/postprocess-llm.md
// 分类依次是改口 10、形似改口 7、列表 5、叙述 5、保护 7、口头禅 5、干净 3；每个模型取它最好的那种提示
export const tidyCategories = [
  { name: '改口', total: 10 },
  { name: '形似改口', total: 7 },
  { name: '列表', total: 5 },
  { name: '叙述', total: 5 },
  { name: '保护', total: 7 },
  { name: '口头禅', total: 5 },
  { name: '干净', total: 3 },
]

export const tidyModels: { name: string; prompt: string; scores: number[] | null; verdict: Verdict; why: string; ref?: boolean }[] = [
  { name: 'Qwen3.5 4B', prompt: '只给系统提示', scores: [8, 6, 5, 5, 7, 4, 3], verdict: 'best', why: '选它：再加示范和 LoRA 就是现在的方案' },
  { name: 'Qwen3.5 9B', prompt: '加示范', scores: [9, 6, 5, 5, 7, 5, 3], verdict: 'ok', why: '和 4B 差不多，啰嗦口语留下「你知道吗」；内存 5.9 GB，慢一倍多' },
  { name: 'Qwen3.5 4B Base', prompt: '续写格式', scores: [9, 6, 5, 5, 7, 5, 3], verdict: 'weak', why: '短句也好，但啰嗦口语基本没整理，会把叙述排成列表、编出日期' },
  { name: 'Qwen3.5 2B 4bit', prompt: '加示范', scores: [5, 7, 5, 5, 7, 5, 3], verdict: 'weak', why: '改口只收一半', ref: true },
  { name: 'Qwen3.5 2B 8bit', prompt: '加示范', scores: [6, 7, 5, 5, 7, 3, 3], verdict: 'weak', why: '同上', ref: true },
  { name: 'Qwen3.5 0.8B', prompt: '加示范', scores: [2, 6, 5, 5, 7, 4, 3], verdict: 'weak', why: '改口几乎不收', ref: true },
  { name: 'MiniCPM5 2B', prompt: '加示范', scores: [5, 7, 4, 5, 7, 0, 3], verdict: 'weak', why: '把听写当成对它的请求去回答', ref: true },
  { name: 'MiniCPM5 1B', prompt: '加示范', scores: [2, 6, 4, 5, 6, 2, 2], verdict: 'weak', why: '同上', ref: true },
  { name: 'Qwen3.8', prompt: '—', scores: null, verdict: 'weak', why: '没跑：最小 27B，4bit 约 15 GB，超过单个模型 10 GB 的上限', ref: true },
]

export const tidySkipped = [
  { name: '整段长文一次处理', why: '6 段只过 1 段：会加标题、把撤回的内容写回去、丢细节' },
  { name: '切块之间传上下文', why: '通过数和单纯切块一样，更慢' },
  { name: '分段交给模型', why: '4B 在每块后面都断开' },
]

export const mediaSkipped = [
  { name: 'Nano、SenseVoice', why: '固定集上已经分出高下，没在视频上重跑；视频要的是不漏不编，Qwen 已经满足' },
  { name: '本机的 faster-whisper、whisper.cpp', why: '中文都不如 Qwen，没在视频上跑' },
]

export const ttsSkipped = [
  { name: 'CosyVoice2', why: '早期在 CPU 上克隆过你的声音，相似度约 0.89；只有 CPU / CUDA 版，Mac 上不能加速，没进这轮' },
  { name: 'CosyVoice3', why: '在 CPU 上跑过 57 条能力样例（指令、细粒度控制、多语种）；同样不能在 Mac 上加速，边生成边播放会断' },
  { name: 'Qwen3-TTS 0.6B', why: '早期在 CPU 上跑过；1.7B 在 MLX 上已经比实时快 4 倍，用不着换小的' },
  { name: 'IndexTTS 2.5 官方 PyTorch 版', why: 'Mac 上只能用 CPU，没试；要查清无声问题才需要它对照' },
  { name: 'OpenVoice', why: '早期列为下一轮的轻量对照，后来横评已有 4 个能在 Mac GPU 上跑的，没测' },
  { name: 'XTTS / Coqui', why: '许可证和维护状态不合适' },
  { name: 'Seed-VC、RVC', why: '是把已有音频换成另一个声音（变声），不是文字转语音' },
  { name: 'Kokoro、KittenTTS、Supertonic、PocketTTS', why: '英文为主，或只有预设声音不能克隆' },
  { name: 'MOSS-TTS 8B、dots、Ming', why: '太大或只支持 NVIDIA / CPU，Mac 上不能加速' },
  { name: 'fish、chatterbox、spark、confucius4', why: 'mlx-audio 里有，没测，中文效果也没查过' },
]
