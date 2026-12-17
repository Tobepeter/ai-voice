import { SoundListen, SoundMake, SoundPick, SoundSummary } from '@/components/sound'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'

// 音效（earshot）：结论一张表；挑素材是真实用法（替 tobe 从候选里挑）；做音效、听声音是逐条明细
export function SoundPage() {
  return (
    <Tabs defaultValue='summary'>
      <TabsList>
        <TabsTrigger value='summary'>结论</TabsTrigger>
        <TabsTrigger value='pick'>挑素材</TabsTrigger>
        <TabsTrigger value='make'>做音效</TabsTrigger>
        <TabsTrigger value='listen'>听声音</TabsTrigger>
      </TabsList>
      <TabsContent value='summary'>
        <SoundSummary />
      </TabsContent>
      <TabsContent value='pick'>
        <SoundPick />
      </TabsContent>
      <TabsContent value='make'>
        <SoundMake />
      </TabsContent>
      <TabsContent value='listen'>
        <SoundListen />
      </TabsContent>
    </Tabs>
  )
}
