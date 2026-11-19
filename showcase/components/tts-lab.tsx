import { useRef, useState } from 'react'
import { CircleHelp, LoaderCircle, Mic, Square, Upload } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Textarea } from '@/components/ui/textarea'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { labModels, refPresets, textPresets } from '@/data/tts-lab'
import { fileUrl } from '@/lib/file'

type Mine = { path: string; seconds: number }
type Result = { id: number; model: string; ref: string; text: string; audio?: string; error?: string; seconds?: number }

const MINE = 'mine'

// 现场试：选模型、参考声音（预设或自己录）、要读的话，点生成就听；结果按时间倒序留着方便对比
// 演示页只放要操作的东西，耗时细节、内存这些在接口返回里有，不往页面上堆
export function TtsLab() {
  const [model, setModel] = useState(labModels[0].key)
  const [ref, setRef] = useState(refPresets[0].key)
  const [refText, setRefText] = useState(refPresets[0].text)
  const [mine, setMine] = useState<Mine>()
  const [textKey, setTextKey] = useState(textPresets[0].key)
  const [text, setText] = useState(textPresets[0].text)
  const [busy, setBusy] = useState(false)
  const [results, setResults] = useState<Result[]>([])

  const pickRef = (key: string) => {
    setRef(key)
    const preset = refPresets.find(item => item.key === key)
    if (preset) setRefText(preset.text)
  }
  const pickText = (key: string) => {
    setTextKey(key)
    setText(textPresets.find(item => item.key === key)?.text ?? '')
  }
  const onMine = (recorded: Mine & { text: string }) => {
    setMine(recorded)
    setRef(MINE)
    setRefText(recorded.text)
  }

  const generate = async () => {
    const id = Date.now()
    const refName = ref === MINE ? '自己录的' : refPresets.find(item => item.key === ref)?.name
    setBusy(true)
    try {
      const response = await fetch('/api/tts/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model, ref: ref === MINE ? mine?.path : ref, refText, text }),
      })
      const data = await response.json()
      setResults(list => [{ id, model, ref: refName, text, ...(data.ok ? data : { error: data.error }) }, ...list])
    } catch (error) {
      setResults(list => [{ id, model, ref: refName, text, error: String(error) }, ...list])
    } finally {
      setBusy(false)
    }
  }

  const refAudio = ref === MINE ? mine?.path : refPresets.find(item => item.key === ref)?.path
  const tooLong = ref === MINE && model === 'omnivoice' && (mine?.seconds ?? 0) > 20

  return (
    <div className='grid gap-4 xl:grid-cols-[minmax(0,32rem)_1fr]'>
      <Card>
        <CardContent className='grid gap-5'>
          <Field label='模型' tip={labModels.map(item => `${item.name}：${item.note}`)}>
            <ToggleGroup value={[model]} onValueChange={value => value[0] && setModel(value[0])} variant='outline' className='flex-wrap'>
              {labModels.map(item => (
                <ToggleGroupItem key={item.key} value={item.key}>
                  {item.name}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          </Field>

          <Field label='参考声音' tip={['自己录：10 秒左右、安静环境、正常语速就够']}>
            <ToggleGroup value={[ref]} onValueChange={value => value[0] && pickRef(value[0])} variant='outline' className='flex-wrap'>
              {refPresets.map(item => (
                <ToggleGroupItem key={item.key} value={item.key}>
                  {item.name}
                </ToggleGroupItem>
              ))}
              <ToggleGroupItem value={MINE}>自己录</ToggleGroupItem>
            </ToggleGroup>
            {ref === MINE ? <Recorder onDone={onMine} /> : null}
            {refAudio ? <audio key={refAudio} controls preload='none' src={fileUrl(refAudio)} className='h-8 w-full' /> : null}
            {tooLong ? <p className='text-destructive'>超过 20 秒，OmniVoice 会读乱</p> : null}
          </Field>

          <Field label='参考文字' tip={['参考录音里说的话，要和录音对上；自己录的会自动转写']}>
            <Textarea value={refText} onChange={event => setRefText(event.target.value)} />
          </Field>

          <Field label='要读的话'>
            <ToggleGroup value={[textKey]} onValueChange={value => value[0] && pickText(value[0])} variant='outline' className='flex-wrap'>
              {textPresets.map(item => (
                <ToggleGroupItem key={item.key} value={item.key}>
                  {item.name}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
            <Textarea value={text} onChange={event => setText(event.target.value)} />
          </Field>

          <Button onClick={generate} disabled={busy || !text.trim() || (ref === MINE && !mine)}>
            {busy ? <LoaderCircle className='animate-spin' /> : null}
            {busy ? '生成中' : '生成'}
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>结果</CardTitle>
          {results.length ? (
            <CardAction>
              <Button variant='ghost' size='sm' onClick={() => setResults([])}>
                清空
              </Button>
            </CardAction>
          ) : null}
        </CardHeader>
        <CardContent className='grid gap-3'>
          {results.map((item, index) => (
            <div key={item.id} className='grid gap-2 rounded-lg border p-3'>
              <div className='flex flex-wrap items-center gap-2'>
                <Badge>{labModels.find(model => model.key === item.model)?.name}</Badge>
                <Badge variant='outline'>{item.ref}</Badge>
                {item.error ? <Badge variant='destructive'>失败</Badge> : <span className='text-muted-foreground tabular-nums'>{item.seconds} 秒</span>}
              </div>
              <p className='line-clamp-1 text-muted-foreground'>{item.text}</p>
              {item.error ? <p className='text-destructive'>{item.error}</p> : <audio controls autoPlay={index === 0} src={fileUrl(item.audio)} className='h-8 w-full' />}
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  )
}

// 一项设置：标题，要说明的收进问号
function Field(props: { label: string; tip?: string[]; children: React.ReactNode }) {
  return (
    <div className='grid gap-2'>
      <div className='flex items-center gap-1 font-medium'>
        {props.label}
        {props.tip ? (
          <Tooltip>
            <TooltipTrigger render={<CircleHelp className='size-4 text-muted-foreground' />} />
            <TooltipContent className='grid gap-1'>
              {props.tip.map(line => (
                <span key={line}>{line}</span>
              ))}
            </TooltipContent>
          </Tooltip>
        ) : null}
      </div>
      {props.children}
    </div>
  )
}

// 录音或上传：交给后端转成 wav 并自动转写出文字稿
function Recorder(props: { onDone: (value: Mine & { text: string }) => void }) {
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const [working, setWorking] = useState(false)
  const [error, setError] = useState<string>()
  const recorder = useRef<MediaRecorder>(undefined)
  const timer = useRef<number>(undefined)
  const file = useRef<HTMLInputElement>(null)

  const send = async (blob: Blob) => {
    setWorking(true)
    setError(undefined)
    try {
      const response = await fetch('/api/tts/upload', { method: 'POST', headers: { 'Content-Type': blob.type || 'application/octet-stream' }, body: blob })
      const data = await response.json()
      if (data.ok) props.onDone(data)
      else setError(data.error)
    } catch (reason) {
      setError(String(reason))
    } finally {
      setWorking(false)
    }
  }

  const start = async () => {
    setError(undefined)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const chunks: Blob[] = []
      const media = new MediaRecorder(stream)
      media.ondataavailable = event => chunks.push(event.data)
      media.onstop = () => {
        stream.getTracks().forEach(track => track.stop())
        send(new Blob(chunks, { type: media.mimeType }))
      }
      media.start()
      recorder.current = media
      setSeconds(0)
      setRecording(true)
      const began = Date.now()
      timer.current = window.setInterval(() => setSeconds((Date.now() - began) / 1000), 200)
    } catch (reason) {
      setError(`拿不到麦克风：${reason}`)
    }
  }

  const stop = () => {
    window.clearInterval(timer.current)
    setRecording(false)
    recorder.current?.stop()
  }

  return (
    <div className='flex flex-wrap items-center gap-2'>
      {recording ? (
        <Button variant='destructive' size='sm' onClick={stop}>
          <Square />
          停止（{seconds.toFixed(0)} 秒）
        </Button>
      ) : (
        <Button variant='outline' size='sm' onClick={start} disabled={working}>
          <Mic />
          开始录音
        </Button>
      )}
      <Button variant='outline' size='sm' onClick={() => file.current?.click()} disabled={working || recording}>
        <Upload />
        上传音频
      </Button>
      <input ref={file} type='file' accept='audio/*' className='hidden' onChange={event => event.target.files?.[0] && send(event.target.files[0])} />
      {working ? (
        <span className='flex items-center gap-1 text-muted-foreground'>
          <LoaderCircle className='size-4 animate-spin' />转 wav、自动转写中
        </span>
      ) : null}
      {error ? <span className='text-destructive'>{error}</span> : null}
    </div>
  )
}
