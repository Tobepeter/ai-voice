import { CircleHelp } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { PlayButton } from '@/components/play-button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useShowcase } from '@/lib/data'
import { groupBy } from '@/lib/utils'

type Output = { model: string; name: string; audio: string; errors: number; similarity: number }
type Voice = { id: string; name: string; source: string; kind: string; ref: string; ref_text: string; text: string; outputs: Output[] }

// 配音场景：不用自己的声音时现成可用的基础人声，按来源分组（播报：配音演员场景录音；角色：Qwen3-TTS 声音设计；情绪：配音演员情绪录音；影视：影视剧片段），每个读一句自己场景的台词
// 错字数不放：转写里的「错」大多是「她 / 他」同音、语气词（啦 / 了）这类，真读错的很少（scores.jsonl 里有）
export function TtsScene() {
  const { data, missing } = useShowcase<{ voices: Voice[] }>('tts-scene')
  if (missing) return <p className='text-muted-foreground'>还没有数据</p>
  if (!data) return null

  const groups = groupBy(data.voices, voice => voice.kind)

  return (
    <Tabs defaultValue={groups[0][0]}>
      <TabsList variant='line'>
        {groups.map(([kind, list]) => (
          <TabsTrigger key={kind} value={kind}>
            {kind}
            <span className='text-muted-foreground'>{list.length}</span>
          </TabsTrigger>
        ))}
      </TabsList>
      {groups.map(([kind, list]) => (
        <TabsContent key={kind} value={kind} className='grid gap-4 md:grid-cols-2 2xl:grid-cols-3'>
          {list.map(voice => (
            <Card key={voice.id}>
              <CardHeader>
                <CardTitle className='flex items-center gap-2'>
                  {voice.name}
                  <Tooltip>
                    <TooltipTrigger render={<CircleHelp className='size-4 text-muted-foreground' />} />
                    <TooltipContent className='grid max-w-80 gap-1'>
                      <span>{voice.source}</span>
                      <span>参考：{voice.ref_text}</span>
                    </TooltipContent>
                  </Tooltip>
                </CardTitle>
              </CardHeader>
              <CardContent className='grid gap-3'>
                <p>{voice.text}</p>
                <div className='flex flex-wrap gap-2'>
                  <PlayButton file={voice.ref}>参考</PlayButton>
                  {voice.outputs.map(output => (
                    <PlayButton key={output.model} file={output.audio}>
                      {output.name.replace(' 1.7B', '')}
                      <span className='opacity-60'>{output.similarity.toFixed(2)}</span>
                    </PlayButton>
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}
        </TabsContent>
      ))}
    </Tabs>
  )
}
