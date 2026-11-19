import { AsideCard, PointsCard } from '@/components/conclusion'
import { TtsCases, TtsSummary } from '@/components/tts-eval'
import { TtsGsv } from '@/components/tts-gsv'
import { TtsRefLength } from '@/components/tts-ref-length'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ttsPoints, ttsSkipped } from '@/data/overview'

// 语音合成：结论（各组分数、要点）在前，逐条听在后
export function TtsPage() {
  return (
    <Tabs defaultValue='summary'>
      <TabsList>
        <TabsTrigger value='summary'>结论</TabsTrigger>
        <TabsTrigger value='cases'>逐条听</TabsTrigger>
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
    </Tabs>
  )
}
