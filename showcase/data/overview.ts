import type { Verdict } from '@/data/verdict'

// 各页「结论」和总览用的数据：每个方案一句话说清为什么，细节留在 docs/ 和 data/reports/，不往页面上堆
export type Pick = { role: string; name: string; why: string; speed: string; memory: string }

export const sttPicks: Pick[] = [
  { role: '现在用', name: 'Qwen3-ASR 0.6B', why: '中英夹杂最准，静音不编字', speed: '100 条 19 秒', memory: '1.4 GB' },
  { role: '建议换成', name: 'Qwen3-ASR 1.7B', why: '中文错字少四成（2.3% → 1.4%），其他一样好', speed: '100 条 25 秒', memory: '2.7 GB' },
  { role: '不用', name: 'FormalASR 1.7B', why: '听完直接出书面稿，省掉整理，但更容易改错意思', speed: '—', memory: '—' },
  { role: '不用', name: 'Whisper', why: '会把英文翻成中文，静音时编出「请点赞订阅」', speed: '—', memory: '—' },
]

export const mediaPicks: Pick[] = [
  { role: '现在用', name: 'Qwen3-ASR 0.6B', why: '8 条视频没有漏句、没有编字幕，只有同音错字', speed: '7 分钟音频 9 秒', memory: '1.4 GB' },
  { role: '不用', name: 'Whisper large-v3', why: '8 条里 3 条出大问题：漏步骤、漏快捷键、变成瑞典语', speed: '7 分钟音频 59 秒', memory: '托管' },
  { role: '不用', name: 'Whisper turbo', why: '1 条漏了后面 7 个快捷键', speed: '7 分钟音频 76 秒', memory: '托管' },
]

export const tidyPicks: Pick[] = [
  { role: '现在用', name: 'Qwen3.5 4B + LoRA', why: '收改口、排列举、去口头禅，不改意思', speed: '一句 1 秒内', memory: '3.5 GB' },
  { role: '一起用', name: '规则层', why: '英文写法、数字、标点这类答案固定的，不过模型', speed: '不占时间', memory: '—' },
  { role: '不换', name: 'MiniCPM5 15B-A2.5B', why: '五个新模型里最接近的，但错字还是多一点，文件大三倍', speed: '一句 1 秒内', memory: '文件 9.1 GB' },
]

export const ttsPicks: Pick[] = [
  { role: '现在用', name: 'Qwen3-TTS 1.7B', why: '错字最少，也最快；参考录音 10 秒就够', speed: '比实时快 4 倍', memory: '10.9 GB' },
  { role: '要更像', name: 'VoxCPM2', why: '音色最像，参考录音有底噪也不掉', speed: '比实时快 1.4 倍', memory: '9.9 GB' },
  { role: '内存紧', name: 'OmniVoice', why: '短句一样准，长段落会漏一段', speed: '比实时快 1.4 倍', memory: '4.2 GB' },
]

// 总览：一件事一行，点了进那一页
export const overview: { page: string; task: string; name: string; why: string; next?: string }[] = [
  { page: 'stt', task: '语音识别', name: 'Qwen3-ASR 0.6B', why: '中英夹杂最准，静音不编字', next: '建议换 1.7B，中文错字少四成' },
  { page: 'media', task: '视频转写', name: 'Qwen3-ASR 0.6B', why: '不漏句、不编字幕' },
  { page: 'vad', task: '长音频切段', name: 'onnx 版 VAD', why: '不会越往后切得越碎' },
  { page: 'tidy', task: '口语整理', name: 'Qwen3.5 4B + LoRA', why: '收改口、去口头禅，不改意思' },
  { page: 'tts', task: '语音合成', name: 'Qwen3-TTS 1.7B', why: '错字最少，比实时快 4 倍', next: '自然度还没人工听' },
  { page: 'sound', task: '音效', name: 'earshot', why: '用英文描述就能做，零点几秒一个', next: '中文描述不行' },
]

// 走完整流程（切块、规则、兜底都开）的成绩，error、clean 来自 model_trial.py 的 561 句公开材料，own 是自制短句 76 条里通过几条
// 汇总见 data/reports/postprocess-llm.md；trained 是专门为整理训练过的
export const tidyRace: { name: string; trained?: boolean; error: number; clean: number; lost: number; own: number }[] = [
  { name: '4B + LoRA（在用）', trained: true, error: 12.7, clean: 1.8, lost: 10, own: 70 },
  { name: 'MiniCPM5 15B-A2.5B', error: 13.8, clean: 2.0, lost: 24, own: 66 },
  { name: 'Spark-X2.6 4B', error: 14.7, clean: 3.9, lost: 18, own: 63 },
  { name: 'Gemma 4 E4B', error: 15.0, clean: 4.5, lost: 29, own: 70 },
  { name: 'Qwen3.5 4B 原版', error: 16.0, clean: 7.0, lost: 28, own: 66 },
  { name: 'dictation-polish 1.7B', trained: true, error: 18.6, clean: 9.1, lost: 72, own: 62 },
  { name: 'ASR-Refiner 4B', trained: true, error: 19.1, clean: 12.4, lost: 44, own: 57 },
]

// 口语整理试过的模型：早期把 42 条通用短句直接交给模型（没有切块、规则、兜底），数字抄自 data/reports/postprocess-llm.md
// 每个模型取它最好的那种提示；分类成绩在报告里
export const tidyModels: { name: string; score: number | null; verdict: Verdict; why: string }[] = [
  { name: 'Qwen3.5 4B', score: 38, verdict: 'best', why: '选它，再加示范和 LoRA 就是现在的方案' },
  { name: 'Qwen3.5 9B', score: 40, verdict: 'ok', why: '和 4B 差不多，啰嗦口语留下「你知道吗」；内存 5.9 GB，慢一倍多' },
  { name: 'Qwen3.5 4B Base', score: 40, verdict: 'weak', why: '短句也好，但啰嗦口语基本没整理，会把叙述排成列表、编出日期' },
  { name: 'Qwen3.5 2B 4bit', score: 37, verdict: 'weak', why: '改口只收一半' },
  { name: 'Qwen3.5 2B 8bit', score: 36, verdict: 'weak', why: '改口只收一半' },
  { name: 'Qwen3.5 0.8B', score: 32, verdict: 'weak', why: '改口几乎不收' },
  { name: 'MiniCPM5 2B', score: 31, verdict: 'weak', why: '把听写当成对它的请求去回答' },
  { name: 'MiniCPM5 1B', score: 27, verdict: 'weak', why: '把听写当成对它的请求去回答' },
  { name: 'Qwen3.8', score: null, verdict: 'weak', why: '没跑：最小 27B，4bit 约 15 GB，超过单个模型 10 GB 的上限' },
]

export const tidySkipped = [
  { name: '整段长文一次处理', why: '6 段只过 1 段：会加标题、把撤回的内容写回去、丢细节' },
  { name: '切块之间传上下文', why: '通过数和单纯切块一样，更慢' },
  { name: '分段交给模型', why: '4B 在每块后面都断开' },
]

export const ttsSkipped = [
  { name: 'CosyVoice2', why: '早期在 CPU 上跑过；只有 CPU / CUDA 版，Mac 上不能加速，没进这轮' },
  { name: 'CosyVoice3', why: '在 CPU 上跑过 57 条能力样例（指令、细粒度控制、多语种）；同样不能在 Mac 上加速，边生成边播放会断' },
  { name: 'Qwen3-TTS 0.6B', why: '早期在 CPU 上跑过；1.7B 在 MLX 上已经比实时快 4 倍，用不着换小的' },
  { name: 'IndexTTS 2.5', why: '出声时音色最像，但五六十字以上的句子常常没声音，是 MLX 移植版的问题' },
  { name: 'GPT-SoVITS', why: '要先训练，Mac 只能用 CPU 训约 23 分钟，训完也没超过不训练的 VoxCPM2' },
  { name: 'OpenVoice', why: '早期列为下一轮的轻量对照，后来横评已有 4 个能在 Mac GPU 上跑的，没测' },
  { name: 'XTTS / Coqui', why: '许可证和维护状态不合适' },
  { name: 'Seed-VC、RVC', why: '是把已有音频换成另一个声音（变声），不是文字转语音' },
  { name: 'Kokoro、KittenTTS、Supertonic、PocketTTS', why: '英文为主，或只有预设声音不能克隆' },
  { name: 'MOSS-TTS 8B、dots、Ming', why: '太大或只支持 NVIDIA / CPU，Mac 上不能加速' },
  { name: 'fish、chatterbox、spark、confucius4', why: 'mlx-audio 里有，没测，中文效果也没查过' },
]
