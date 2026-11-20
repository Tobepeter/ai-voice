import { CircleHelp } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useShowcase } from '@/lib/data'
import { fileUrl } from '@/lib/file'

type Output = { model: string; name: string; audio: string; errors: number; similarity: number }
type Voice = { id: string; name: string; source: string; real: boolean; ref: string; ref_text: string; text: string; outputs: Output[] }

// 配音场景：不用自己的声音时现成可用的基础人声（真人配音演员录音 + Qwen3-TTS 声音设计），每个读一句自己场景的台词
// 错字数不放：转写里的「错」只有「她 / 他」同音和反派开头的冷笑，实际都读对了（scores.jsonl 里有）
export function TtsScene() {
  const { data, missing } = useShowcase<{ voices: Voice[] }>('tts-scene')
  if (missing) return <p className='text-muted-foreground'>还没有数据</p>
  if (!data) return null

  return (
    <div className='grid gap-4 md:grid-cols-2 2xl:grid-cols-3'>
      {data.voices.map(voice => (
        <Card key={voice.id}>
          <CardHeader>
            <CardTitle className='flex items-center gap-2'>
              {voice.name}
              <Badge variant='outline'>{voice.real ? '真人' : '设计'}</Badge>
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
            <Track label='参考' src={voice.ref} />
            {voice.outputs.map(output => (
              <Track key={output.model} label={output.name} src={output.audio} note={output.similarity.toFixed(2)} />
            ))}
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

function Track(props: { label: string; src: string; note?: string }) {
  return (
    <div className='grid gap-1'>
      <div className='flex items-center justify-between text-muted-foreground'>
        <span>{props.label}</span>
        {props.note ? <span className='tabular-nums'>{props.note}</span> : null}
      </div>
      <audio controls preload='none' src={fileUrl(props.src)} className='h-8 w-full' />
    </div>
  )
}
