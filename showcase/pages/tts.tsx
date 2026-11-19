import { PointsCard, SkippedCard } from '@/components/conclusion'
import { TtsCases, TtsSummary } from '@/components/tts-eval'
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
        <SkippedCard items={ttsSkipped} />
        <PointsCard points={ttsPoints} />
      </TabsContent>
      <TabsContent value='cases'>
        <TtsCases />
      </TabsContent>
    </Tabs>
  )
}
