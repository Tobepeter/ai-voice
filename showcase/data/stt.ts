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
