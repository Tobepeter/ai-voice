import type { Verdict } from '@/data/verdict'

// 识别对比的数据形状，和 scripts/showcase/export.py 的 stt() 对应
export type Run = [reference: string, output: string, errors: number]

export type SttCase = {
  id: string
  group: Group
  audio: string
  seconds: number
  reference: string
  results: Record<string, { text: string; errors: number; runs: Run[] }>
}

export type SttModel = {
  key: string
  name: string
  note: string
  scores: Record<Group, { errors: number; total: number }>
}

export type Group = 'mixed' | 'zh' | 'en' | 'silence'

export const groups: { key: Group; label: string; metric: string }[] = [
  { key: 'zh', label: '中文朗读', metric: 'CER' },
  { key: 'mixed', label: '中英夹杂对话', metric: 'MER' },
  { key: 'en', label: '英文朗读', metric: 'WER' },
  { key: 'silence', label: '纯静音', metric: '' },
]

// 速度、内存和评价不在导出数据里，来自选型结论（docs/stt-research.md）
export const modelNotes: Record<string, { verdict: Verdict; speed: string; memory: string; issue?: string }> = {
  qwen: { verdict: 'best', speed: '约 19 秒', memory: '约 1.4 GB', issue: '同音人名偶尔错' },
  nano: { verdict: 'good', speed: '约 100 秒', memory: '约 6 GB', issue: '慢、占内存，要 torch' },
  sherpa: { verdict: 'ok', speed: '约 11 秒', memory: '约 1.1 GB', issue: '中文错得多一些' },
  whisper: { verdict: 'weak', speed: '托管', memory: '不占本机', issue: '把英文翻成中文，静音编出「请点赞订阅」' },
  turbo: { verdict: 'weak', speed: '托管', memory: '不占本机', issue: '同上' },
}
