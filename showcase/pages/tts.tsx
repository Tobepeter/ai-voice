import { useState } from 'react'
import { DataState } from '@/components/data-state'
import { TtsEval } from '@/components/tts-eval'
import { Badge } from '@/components/ui/badge'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Item, ItemContent, ItemDescription, ItemGroup, ItemTitle } from '@/components/ui/item'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useShowcase } from '@/lib/data'
import { fileUrl } from '@/lib/file'

type Sample = { title: string; audio: string; text: string; instruction?: string; reference?: string }
type Group = { key: string; title: string; note: string; samples: Sample[] }

// 语音合成：横评（同一批用例、几个模型并排）和以前零散跑过的样本分开
export function TtsPage() {
  return (
    <Tabs defaultValue='eval'>
      <TabsList>
        <TabsTrigger value='eval'>横评</TabsTrigger>
        <TabsTrigger value='samples'>以前的样本</TabsTrigger>
      </TabsList>
      <TabsContent value='eval'>
        <TtsEval />
      </TabsContent>
      <TabsContent value='samples'>
        <Samples />
      </TabsContent>
    </Tabs>
  )
}

// 以前的样本：左边挑一组，右边逐个试听；克隆组先放参考录音
function Samples() {
  const { data, missing } = useShowcase<{ groups: Group[] }>('tts')
  const [key, setKey] = useState<string>()
  if (!data) return <DataState missing={missing} />
  const curr = data.groups.find(group => group.key === key) ?? data.groups[0]
  const reference = curr.samples.find(sample => sample.reference)?.reference

  return (
    <div className='grid gap-4 lg:grid-cols-[16rem_1fr]'>
      <ItemGroup className='gap-2'>
        {data.groups.map(group => (
          <Item key={group.key} variant={group.key === curr.key ? 'muted' : 'outline'} size='sm' render={<button type='button' onClick={() => setKey(group.key)} />}>
            <ItemContent>
              <ItemTitle>{group.title}</ItemTitle>
              <ItemDescription>{group.samples.length} 段</ItemDescription>
            </ItemContent>
          </Item>
        ))}
      </ItemGroup>

      <ScrollArea className='h-[calc(100vh-14rem)]'>
        <div className='grid gap-4 pr-3'>
          {curr.note || reference ? (
            <Card>
              <CardHeader>
                <CardTitle>{curr.title}</CardTitle>
                <CardDescription>{curr.note}</CardDescription>
                {reference ? (
                  <CardAction>
                    <Badge variant='outline'>参考录音</Badge>
                  </CardAction>
                ) : null}
              </CardHeader>
              {reference ? (
                <CardContent>
                  <audio controls preload='none' src={fileUrl(reference)} className='w-full' />
                </CardContent>
              ) : null}
            </Card>
          ) : null}
          <div className='grid gap-4 md:grid-cols-2 2xl:grid-cols-3'>
            {curr.samples.map(sample => (
              <Card key={sample.audio} size='sm'>
                <CardHeader>
                  <CardTitle>{sample.title}</CardTitle>
                  {sample.instruction ? (
                    <CardDescription className='line-clamp-2' title={sample.instruction}>
                      {sample.instruction}
                    </CardDescription>
                  ) : null}
                </CardHeader>
                <CardContent className='grid gap-3'>
                  <p>{sample.text}</p>
                  <audio controls preload='none' src={fileUrl(sample.audio)} className='w-full' />
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      </ScrollArea>
    </div>
  )
}
