import type { Verdict } from '@/data/verdict'

// 识别测过的全部配置，同一批 96 条有参考的录音 + 3 条纯静音
// 数字抄自 data/reports/fair-stt.md（CPU、Metal 两张表和静音出字）、priority-stt.md（Qwen、Apple）、qwen-size（1.7B）、groq-fair（托管 Whisper）
// 没测的项写 null，表格里显示「—」
export type SttRow = {
  name: string
  where: string
  zh: number | null
  mixed: number | null
  en: number | null
  silence: number | null
  seconds: number | null
  memory: number | null
  verdict: Verdict
  why: string
  // 没有比较意义：同一个模型的慢版本、明显差一截、或只跑了几条
  ref?: boolean
}

export const sttFamilies: { name: string; rows: SttRow[] }[] = [
  {
    name: '在用',
    rows: [
      { name: 'Qwen3-ASR 0.6B 8bit', where: '本机 MLX', zh: 2.3, mixed: 9.71, en: 2.06, silence: 0, seconds: 19.1, memory: 1.36, verdict: 'best', why: '日常首选：中英夹杂最准、静音不编字' },
      { name: 'Fun-ASR-Nano', where: '本机 CPU', zh: 1.06, mixed: 10.34, en: 1.18, silence: 2, seconds: 99.7, memory: 6.07, verdict: 'good', why: '中文备用：最准，但慢 5 倍、要 torch' },
      { name: 'SenseVoice INT8（sherpa-onnx）', where: '本机 CPU', zh: 3.72, mixed: 12.11, en: 2.35, silence: 3, seconds: 11.3, memory: 1.08, verdict: 'ok', why: '极速备用：最快最轻，中文错得多些' },
    ],
  },
  {
    name: '候选',
    rows: [{ name: 'Qwen3-ASR 1.7B 8bit', where: '本机 MLX', zh: 1.42, mixed: 9.84, en: 2.06, silence: 0, seconds: 24.7, memory: 2.68, verdict: 'good', why: '你的录音里明显更准，内存多一倍' }],
  },
  {
    name: '阿里 FunASR 的其他模型',
    rows: [
      { name: 'Paraformer-zh', where: '本机 CPU', zh: 1.6, mixed: 10.7, en: 12.4, silence: 3, seconds: 47.6, memory: 2.22, verdict: 'weak', why: '英文错得太多' },
      {
        name: 'SenseVoice small（FunASR）',
        where: '本机 CPU',
        zh: 4.6,
        mixed: 12.1,
        en: 2.4,
        silence: 2,
        seconds: 51.4,
        memory: 2.27,
        verdict: 'ok',
        why: '和 sherpa 版是同一个模型，慢 4 倍',
        ref: true,
      },
    ],
  },
  {
    name: 'faster-whisper（CPU INT8）',
    rows: [
      { name: 'tiny', where: '本机 CPU', zh: 26.7, mixed: 92.3, en: 5.9, silence: 3, seconds: 33.5, memory: 0.62, verdict: 'weak', why: '中文基本不能用，会无限重复', ref: true },
      { name: 'base', where: '本机 CPU', zh: 20.5, mixed: 46.3, en: 3.5, silence: 1, seconds: 60.1, memory: 0.85, verdict: 'weak', why: '中文错太多', ref: true },
      { name: 'small', where: '本机 CPU', zh: 8.3, mixed: 17.7, en: 2.1, silence: 3, seconds: 197.7, memory: 1.29, verdict: 'weak', why: '中文错得多，还慢', ref: true },
      { name: 'medium', where: '本机 CPU', zh: 4.6, mixed: 21.1, en: 1.5, silence: 3, seconds: 834.2, memory: 2.13, verdict: 'weak', why: '比实时还慢', ref: true },
      { name: 'turbo', where: '本机 CPU', zh: 5.5, mixed: 16.6, en: 0.9, silence: 3, seconds: 832.1, memory: 2.34, verdict: 'weak', why: '英文最准，但比实时还慢', ref: true },
      { name: 'large-v3', where: '本机 CPU', zh: 3.9, mixed: 15.1, en: 2.6, silence: 3, seconds: 1326.4, memory: 3.66, verdict: 'weak', why: '100 条要 22 分钟', ref: true },
    ],
  },
  {
    name: 'whisper.cpp（Metal 加速）',
    rows: [
      { name: 'base', where: '本机 Metal', zh: 21.2, mixed: 24.7, en: 3.5, silence: 2, seconds: 9.2, memory: 0.4, verdict: 'weak', why: '最快，但中文错太多', ref: true },
      { name: 'small', where: '本机 Metal', zh: 9.2, mixed: 18.2, en: 1.2, silence: 3, seconds: 19.0, memory: 0.87, verdict: 'weak', why: '和 Qwen 一样快，中文错 4 倍', ref: true },
      { name: 'large-v3-turbo Q5', where: '本机 Metal', zh: 6.0, mixed: 16.0, en: 1.2, silence: 3, seconds: 64.9, memory: 0.86, verdict: 'ok', why: 'Whisper 里最均衡，中文仍不如 Qwen' },
      { name: 'large-v3-turbo', where: '本机 Metal', zh: 6.2, mixed: 15.3, en: 1.2, silence: 3, seconds: 74.8, memory: 1.91, verdict: 'ok', why: '和 Q5 差不多，内存翻倍' },
      { name: 'large-v3', where: '本机 Metal', zh: 5.3, mixed: 15.3, en: 1.8, silence: 3, seconds: 119.0, memory: 3.97, verdict: 'weak', why: '慢，中文仍不如 Qwen' },
    ],
  },
  {
    name: 'whisper.cpp（CPU）',
    rows: [
      { name: 'base', where: '本机 CPU', zh: 19.6, mixed: 25.7, en: 3.2, silence: 2, seconds: 128.0, memory: 0.4, verdict: 'weak', why: '有 Metal 版就不用 CPU 版', ref: true },
      { name: 'small', where: '本机 CPU', zh: 8.8, mixed: 18.8, en: 2.1, silence: 3, seconds: 376.9, memory: 0.87, verdict: 'weak', why: '同上', ref: true },
      { name: 'large-v3-turbo Q5', where: '本机 CPU', zh: 5.7, mixed: 17.0, en: 1.8, silence: 3, seconds: 1538.6, memory: 0.93, verdict: 'weak', why: '同上', ref: true },
      { name: 'large-v3-turbo', where: '本机 CPU', zh: 5.8, mixed: 16.5, en: 1.2, silence: 3, seconds: 1536.7, memory: 1.91, verdict: 'weak', why: '同上', ref: true },
      { name: 'large-v3', where: '本机 CPU', zh: 5.3, mixed: 16.0, en: 1.8, silence: 3, seconds: 1720.4, memory: 3.96, verdict: 'weak', why: '同上', ref: true },
    ],
  },
  {
    name: '托管',
    rows: [
      { name: 'Whisper large-v3', where: 'Groq', zh: 4.6, mixed: 24.72, en: 1.47, silence: 3, seconds: null, memory: null, verdict: 'weak', why: '把英文翻成中文，静音编「请点赞订阅」，视频漏句' },
      { name: 'Whisper large-v3-turbo', where: 'Groq', zh: 5.66, mixed: 20.81, en: 1.47, silence: 3, seconds: null, memory: null, verdict: 'weak', why: '同上' },
    ],
  },
  {
    name: '只跑了几条',
    rows: [
      {
        name: 'mlx-whisper turbo',
        where: '本机 MLX',
        zh: null,
        mixed: null,
        en: null,
        silence: null,
        seconds: null,
        memory: null,
        verdict: 'weak',
        why: '5 条探针里混读漏字明显，看不出比 whisper.cpp 好，没跑全量',
        ref: true,
      },
      {
        name: 'Apple SpeechTranscriber',
        where: '系统自带',
        zh: null,
        mixed: null,
        en: null,
        silence: 2,
        seconds: null,
        memory: null,
        verdict: 'weak',
        why: '4 条中文、混读能用，但纯静音编出「我」，没跑全量',
        ref: true,
      },
    ],
  },
]

// 看过资料、没装来测的，和没有比较意义的放在一起
export const sttSkipped = [
  { name: 'FireRedASR2 / 2S', why: '只看了资料，本机跑的成本和收益都没证明' },
  { name: 'WhisperX', why: '它的长处是逐字对齐和说话人区分，现在用不上' },
  { name: 'Qwen ForcedAligner', why: '做精确字幕才需要，等有这个需求再说' },
  { name: '云端识别（百炼等）', why: '主线是本机；百炼只查了价格，约 0.79 元一小时音频，没实测' },
]
