import { useEffect, useRef, useState } from 'react'
import { DataState } from '@/components/data-state'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { cn } from '@/lib/utils'
import { useShowcase } from '@/lib/data'
import { fileUrl } from '@/lib/file'

type Span = [start: number, end: number]
type VadData = { audio: string; seconds: number; old: Span[]; vad: Span[]; stt: { start: number; end: number; text: string }[] }

// 长音频切段：三条时间轴对比怎么切，点一段就从那里播放；下面是现在 stt 每段的文字
export function VadPage() {
  const { data, missing } = useShowcase<VadData>('vad')
  const audio = useRef<HTMLAudioElement>(null)
  const [time, setTime] = useState(0)

  useEffect(() => {
    const element = audio.current
    if (!element) return
    const onTime = () => setTime(element.currentTime)
    element.addEventListener('timeupdate', onTime)
    return () => element.removeEventListener('timeupdate', onTime)
  }, [data])

  if (!data) return <DataState missing={missing} />
  const seek = (start: number) => {
    if (!audio.current) return
    audio.current.currentTime = start
    audio.current.play()
  }
  const rows = [
    { label: '原来：PyTorch 版 VAD', note: '说话越久静音阈值越低，后半段越切越碎', spans: data.old },
    { label: '现在：onnx 版 VAD', note: '固定按 1.5 秒停顿切', spans: data.vad },
    { label: '现在 stt 实际送进模型的段', note: '一口气超过 25 秒的，在 15–25 秒之间最安静处再切一刀', spans: data.stt.map(item => [item.start, item.end] as Span) },
  ]

  return (
    <div className='grid gap-4'>
      <Card>
        <CardHeader>
          <CardTitle>7 分钟拼接音频怎么切</CardTitle>
          <CardDescription>8 条真实视频的声音首尾相接；橙色是短于 2 秒的碎段，点任意一段从那里开始播放</CardDescription>
        </CardHeader>
        <CardContent className='grid gap-4'>
          <audio ref={audio} controls preload='metadata' src={fileUrl(data.audio)} className='w-full' />
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className='w-60'>切法</TableHead>
                <TableHead className='w-20'>段数</TableHead>
                <TableHead className='w-24'>短于 2 秒</TableHead>
                <TableHead>时间轴</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map(row => (
                <TableRow key={row.label}>
                  <TableCell className='whitespace-normal'>
                    <div className='font-medium'>{row.label}</div>
                    <div className='text-muted-foreground'>{row.note}</div>
                  </TableCell>
                  <TableCell>{row.spans.length}</TableCell>
                  <TableCell>{row.spans.filter(([start, end]) => end - start < 2).length}</TableCell>
                  <TableCell>
                    <Timeline spans={row.spans} seconds={data.seconds} time={time} onSeek={seek} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>现在每段识别出的文字</CardTitle>
          <CardDescription>正在播放的那段高亮，点一行跳过去</CardDescription>
        </CardHeader>
        <CardContent>
          <ScrollArea className='h-80'>
            <Table>
              <TableBody>
                {data.stt.map(item => (
                  <TableRow key={item.start} className={cn('cursor-pointer', time >= item.start && time < item.end && 'bg-muted')} onClick={() => seek(item.start)}>
                    <TableCell className='w-32 tabular-nums'>
                      {clock(item.start)} – {clock(item.end)}
                    </TableCell>
                    <TableCell className='whitespace-normal'>{item.text || <span className='text-muted-foreground'>（没有文字）</span>}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </ScrollArea>
        </CardContent>
      </Card>
    </div>
  )
}

// 一条时间轴：每段一个色块，竖线是播放位置
function Timeline(props: { spans: Span[]; seconds: number; time: number; onSeek: (start: number) => void }) {
  const percent = (value: number) => `${(value / props.seconds) * 100}%`

  return (
    <div className='relative h-8 w-full min-w-80 overflow-hidden rounded-md bg-muted'>
      {props.spans.map(([start, end]) => (
        <button
          key={start}
          type='button'
          title={`${clock(start)} – ${clock(end)}，${(end - start).toFixed(1)} 秒`}
          onClick={() => props.onSeek(start)}
          className={cn('absolute inset-y-1 rounded-sm border-x border-background bg-muted-foreground/40 hover:bg-muted-foreground/70', end - start < 2 && 'bg-primary hover:bg-primary')}
          style={{ left: percent(start), width: percent(end - start) }}
        />
      ))}
      <div className='pointer-events-none absolute inset-y-0 w-0.5 bg-foreground' style={{ left: percent(props.time) }} />
    </div>
  )
}

function clock(seconds: number) {
  const minutes = Math.floor(seconds / 60)
  return `${minutes}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`
}
