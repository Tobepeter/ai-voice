import { PickCard } from '@/components/conclusion'
import { mediaPicks, sttPicks, tidyPicks, ttsPicks } from '@/data/overview'

// 总览：每件事怎么选，一屏看完；细节去各页
export function OverviewPage() {
  return (
    <div className='grid gap-4'>
      <PickCard title='语音识别' picks={sttPicks} />
      <PickCard title='视频转写' picks={mediaPicks} />
      <PickCard title='口语整理' picks={tidyPicks} />
      <PickCard title='语音合成' description='只有机器打分，还没人工听' picks={ttsPicks} />
    </div>
  )
}
