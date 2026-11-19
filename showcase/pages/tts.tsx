import { TtsCases, TtsSummary } from '@/components/tts-eval'

// 语音合成：模型对比看各组分数，逐条听按组切 Tab 并排试听
export function TtsPage() {
  return <TtsSummary />
}

export function TtsCasesPage() {
  return <TtsCases />
}
