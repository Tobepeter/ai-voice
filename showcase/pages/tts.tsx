import { AsideCard, PointsCard } from '@/components/conclusion'
import { TtsCases, TtsSummary } from '@/components/tts-eval'
import { TtsGsv } from '@/components/tts-gsv'
import { TtsLab } from '@/components/tts-lab'
import { TtsRefLength } from '@/components/tts-ref-length'
import { TtsScene } from '@/components/tts-scene'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ttsPoints, ttsSkipped } from '@/data/overview'

// 语音合成：结论（各组分数、要点）在前，逐条听在后；配音场景是现成的基础人声；现场试可以选模型和参考声音当场生成
export function TtsPage() {
  return (
    <Tabs defaultValue='summary'>
      <TabsList>
        <TabsTrigger value='summary'>结论</TabsTrigger>
        <TabsTrigger value='cases'>逐条听</TabsTrigger>
        <TabsTrigger value='scene'>配音场景</TabsTrigger>
        <TabsTrigger value='lab'>现场试</TabsTrigger>
      </TabsList>
      <TabsContent value='summary' className='grid gap-4'>
        <TtsSummary />
        <TtsRefLength />
        <TtsGsv />
        <AsideCard items={ttsSkipped} />
        <PointsCard points={ttsPoints} />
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
