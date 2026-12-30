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

// 真人录音上 0.6B 和 1.7B 写得不一样的句子，对应 stt_size()；runs 是 [0.6B 写的, 1.7B 写的, 是否不同]
export type SizeCase = { id: string; audio: string; verdict: SizeVerdict; runs: [small: string, large: string, differs: boolean][] }
export type SizeVerdict = 'unsure' | 'large' | 'small' | 'both' | 'same'

export const sizeVerdicts: { key: SizeVerdict; label: string }[] = [
  { key: 'unsure', label: '拿不准' },
  { key: 'large', label: '1.7B 更好' },
  { key: 'small', label: '0.6B 更好' },
  { key: 'both', label: '都错' },
  { key: 'same', label: '意思一样' },
]

export type Group = 'mixed' | 'zh' | 'en' | 'silence'

export const groups: { key: Group; label: string; metric: string }[] = [
  { key: 'zh', label: '中文朗读', metric: 'CER' },
  { key: 'mixed', label: '中英夹杂对话', metric: 'MER' },
  { key: 'en', label: '英文朗读', metric: 'WER' },
  { key: 'silence', label: '纯静音', metric: '' },
]
