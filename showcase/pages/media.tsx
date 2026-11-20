import { useState } from 'react'
import { AsideCard, PickCard, PointsCard } from '@/components/conclusion'
import { DataState } from '@/components/data-state'
import { Badge } from '@/components/ui/badge'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Item, ItemContent, ItemGroup, ItemTitle } from '@/components/ui/item'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { mediaPicks, mediaPoints, mediaSkipped } from '@/data/overview'
import { useShowcase } from '@/lib/data'
import { fileUrl } from '@/lib/file'

type Video = {
  name: string
  video: string
  kind: string
  expect: string
  seconds: number
  outputs: { key: string; name: string; text: string; seconds?: number }[]
}

// 视频转写：结论（怎么选、要点）在前；逐条是左边挑视频，右边看视频、期望和三个模型的全文
export function MediaPage() {
  return (
    <Tabs defaultValue='summary'>
      <TabsList>
        <TabsTrigger value='summary'>结论</TabsTrigger>
        <TabsTrigger value='cases'>逐条看</TabsTrigger>
      </TabsList>
      <TabsContent value='summary' className='grid gap-4'>
        <PickCard title='有比较意义的：8 条真实视频' description='B 站、抖音、小红书的口播和教程，看重不漏、不编，同音错字可以接受' picks={mediaPicks} />
        <AsideCard items={mediaSkipped} />
        <PointsCard points={mediaPoints} />
      </TabsContent>
      <TabsContent value='cases'>
        <Videos />
      </TabsContent>
    </Tabs>
  )
}

function Videos() {
  const { data, missing } = useShowcase<{ items: Video[] }>('media')
  const [currName, setCurrName] = useState<string>()
  if (!data) return <DataState missing={missing} />
  const curr = data.items.find(item => item.name === currName) ?? data.items[0]

  return (
    <div className='grid gap-4 lg:grid-cols-[18rem_1fr]'>
      <ItemGroup className='gap-2'>
        {data.items.map(item => (
          <Item key={item.name} variant={item.name === curr.name ? 'muted' : 'outline'} size='sm' render={<button type='button' onClick={() => setCurrName(item.name)} />}>
            <ItemContent>
              <ItemTitle>{item.kind}</ItemTitle>
            </ItemContent>
          </Item>
        ))}
      </ItemGroup>

      <div className='grid content-start gap-4'>
        <div className='grid gap-2'>
          <video key={curr.video} controls preload='metadata' src={fileUrl(curr.video)} className='max-h-[24rem] w-full rounded-xl bg-muted' />
          <p className='text-muted-foreground'>期望：{curr.expect}</p>
        </div>
        <div className='grid gap-4 xl:grid-cols-3'>
          {curr.outputs.map(output => (
            <Card key={output.key}>
              <CardHeader>
                <CardTitle>{output.name}</CardTitle>
                <CardAction>{output.key === 'qwen' ? <Badge>本机</Badge> : <Badge variant='outline'>Groq 托管</Badge>}</CardAction>
              </CardHeader>
              <CardContent>
                <ScrollArea className='h-72'>
                  <p className='pr-3 whitespace-pre-wrap'>{output.text || <span className='text-muted-foreground'>（空）</span>}</p>
                </ScrollArea>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </div>
  )
}
