import { Picks, Skipped } from '@/components/conclusion'
import { TtsCases, TtsSummary } from '@/components/tts-eval'
import { TtsGsv } from '@/components/tts-gsv'
import { TtsLab } from '@/components/tts-lab'
import { TtsRefLength } from '@/components/tts-ref-length'
import { TtsScene } from '@/components/tts-scene'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ttsPicks, ttsSkipped } from '@/data/overview'

// 语音合成：结论 / 全部对比（各组分数）/ 逐条听 / 配音场景（现成的基础人声）/ 现场试（当场生成）
export function TtsPage() {
  return (
    <Tabs defaultValue='summary'>
      <TabsList>
        <TabsTrigger value='summary'>结论</TabsTrigger>
        <TabsTrigger value='all'>全部对比</TabsTrigger>
        <TabsTrigger value='cases'>逐条听</TabsTrigger>
        <TabsTrigger value='scene'>配音场景</TabsTrigger>
        <TabsTrigger value='lab'>现场试</TabsTrigger>
      </TabsList>
      <TabsContent value='summary'>
        <Picks picks={ttsPicks} tip='只有机器打分：转回文字看说没说对，和参考录音比像不像；自然度还没人工听' />
      </TabsContent>
      <TabsContent value='all' className='grid gap-4'>
        <TtsSummary />
        <TtsRefLength />
        <TtsGsv />
        <Skipped items={ttsSkipped} />
      </TabsContent>
      <TabsContent value='cases'>
        <TtsCases />
      </TabsContent>
      <TabsContent value='scene'>
        <TtsScene />
      </TabsContent>
      <TabsContent value='lab'>
        <TtsLab />
      </TabsContent>
    </Tabs>
  )
}
