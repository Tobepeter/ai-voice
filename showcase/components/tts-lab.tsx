import { useRef, useState } from 'react'
import { CircleHelp, LoaderCircle, Mic, RotateCcw, Square, Upload } from 'lucide-react'
import { PlayButton } from '@/components/play-button'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { labModels, refPresets, textPresets } from '@/data/tts-lab'
import { cn, groupBy } from '@/lib/utils'

type Mine = { path: string; seconds: number; text: string }
type Result = { id: number; model: string; ref: string; text: string; audio?: string; error?: string; seconds?: number }

const MINE = 'mine'
const LINE = 'line'
// 预设分行：常用一行，配音声音按来源每组一行
const rows = groupBy(refPresets, item => item.group ?? '')

// 现场试：选模型、参考声音（现成的，或当场录一段）、要读的话，点生成就听；结果按时间倒序留着方便对比
// 演示页只放要操作的东西，耗时细节、内存这些在接口返回里有，不往页面上堆
export function TtsLab() {
  const [model, setModel] = useState(labModels[0].key)
  const [ref, setRef] = useState(refPresets[0].key)
  const [mine, setMine] = useState<Mine>()
  const [useText, setUseText] = useState(true)
  const [refText, setRefText] = useState(refPresets[0].text)
  const [textKey, setTextKey] = useState(textPresets[0].key)
  const [text, setText] = useState(textPresets[0].text)
  const [busy, setBusy] = useState(false)
  const [results, setResults] = useState<Result[]>([])
  const preset = refPresets.find(item => item.key === ref)

  // 配音场景的声音带一句自己的台词，选中就换成它；换回别的声音时台词也退回普通句子
  const pickPreset = (key: string) => {
    const next = refPresets.find(item => item.key === key)
    setRef(key)
    setRefText(next?.text ?? '')
    if (next?.line) {
      setTextKey(LINE)
      setText(next.line)
    } else if (textKey === LINE) pickText(textPresets[0].key)
  }
  const pickMine = (recorded: Mine) => {
    setMine(recorded)
    setRef(MINE)
    setRefText(recorded.text)
    if (textKey === LINE) pickText(textPresets[0].key)
  }
  const pickText = (key: string) => {
    setTextKey(key)
    setText(key === LINE ? (preset?.line ?? '') : (textPresets.find(item => item.key === key)?.text ?? ''))
  }

  const generate = async () => {
    const id = Date.now()
    const refName = (ref === MINE ? '当场录的' : refPresets.find(item => item.key === ref)?.name) + (useText ? '' : '（不带文字）')
    setBusy(true)
    try {
      const response = await fetch('/api/tts/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model, ref: ref === MINE ? mine?.path : ref, refText: useText ? refText : null, text }),
      })
      const data = await response.json()
      setResults(list => [{ id, model, ref: refName, text, ...(data.ok ? data : { error: data.error }) }, ...list])
    } catch (error) {
      setResults(list => [{ id, model, ref: refName, text, error: String(error) }, ...list])
    } finally {
      setBusy(false)
    }
  }

  const tooLong = ref === MINE && model === 'omnivoice' && (mine?.seconds ?? 0) > 20

  return (
    <div className='grid gap-4 xl:grid-cols-[minmax(0,34rem)_1fr]'>
      <Card>
        <CardContent className='grid gap-6'>
          <Field label='参考声音' tip={['想克隆谁的声音，就给一段谁的录音', '10 秒左右、安静环境、正常语速就够']}>
            <div className='grid gap-2'>
              <div className='flex items-center gap-2 text-muted-foreground'>
                现成的声音
                {preset ? <PlayButton key={preset.path} file={preset.path} /> : null}
              </div>
              {rows.map(([group, list]) => (
                <div key={group} className='flex items-start gap-2'>
                  {group ? <span className='w-12 shrink-0 pt-1.5 text-muted-foreground'>{group}</span> : null}
                  <ToggleGroup value={[ref]} onValueChange={value => value[0] && pickPreset(value[0])} variant='outline' className='flex-wrap'>
                    {list.map(item => (
                      <ToggleGroupItem key={item.key} value={item.key}>
                        {item.name}
                      </ToggleGroupItem>
                    ))}
                  </ToggleGroup>
                </div>
              ))}
            </div>
            <MyVoice mine={mine} selected={ref === MINE} onDone={pickMine} onSelect={() => mine && pickMine(mine)} />
            {tooLong ? <p className='text-destructive'>超过 20 秒，OmniVoice 会读乱，重录短一点</p> : null}
          </Field>

          <Field
            label='参考文字'
            tip={['参考录音里说的话：预设的已配好；自己录的用本机 stt（Qwen3-ASR）自动转写，错了可以改', '开着更像；关掉只学音色，Qwen3-TTS 和 VoxCPM2 会差一些']}
            action={<Switch checked={useText} onCheckedChange={setUseText} />}
          >
            {/* 预设的文字和录音逐字对应，只读；自己录的是自动转写，可以改 */}
            {useText ? ref === MINE ? <Textarea value={refText} onChange={event => setRefText(event.target.value)} /> : <p className='text-muted-foreground'>{refText}</p> : null}
          </Field>

          <Field label='要读的话'>
            <ToggleGroup value={[textKey]} onValueChange={value => value[0] && pickText(value[0])} variant='outline' className='flex-wrap'>
              {preset?.line ? <ToggleGroupItem value={LINE}>配套台词</ToggleGroupItem> : null}
              {textPresets.map(item => (
                <ToggleGroupItem key={item.key} value={item.key}>
                  {item.name}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
            <Textarea value={text} onChange={event => setText(event.target.value)} />
          </Field>

          <Field label='模型' tip={labModels.map(item => `${item.name}：${item.note}`)}>
            <ToggleGroup value={[model]} onValueChange={value => value[0] && setModel(value[0])} variant='outline' className='flex-wrap'>
              {labModels.map(item => (
                <ToggleGroupItem key={item.key} value={item.key}>
                  {item.name}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          </Field>

          <Button size='lg' onClick={generate} disabled={busy || !text.trim() || (ref === MINE && !mine)}>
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
            <div key={item.id} className='flex items-center gap-3 rounded-lg border p-2'>
              {item.error ? <Badge variant='destructive'>失败</Badge> : <PlayButton file={item.audio!} autoPlay={index === 0} />}
              <div className='grid min-w-0 gap-1'>
                <div className='flex flex-wrap items-center gap-2'>
                  <Badge>{labModels.find(model => model.key === item.model)?.name}</Badge>
                  <Badge variant='outline'>{item.ref}</Badge>
                </div>
                <p className={cn('line-clamp-1', item.error ? 'text-destructive' : 'text-muted-foreground')}>{item.error ?? item.text}</p>
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  )
}

// 一项设置：标题，要说明的收进问号，右边可以放开关
function Field(props: { label: string; tip?: string[]; action?: React.ReactNode; children?: React.ReactNode }) {
  return (
    <div className='grid gap-3'>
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
        {props.action ? <div className='ml-auto'>{props.action}</div> : null}
      </div>
      {props.children}
    </div>
  )
}

// 当场录的声音：放在现成声音下面，录音或上传；录完自动转写，选中时高亮
function MyVoice(props: { mine?: Mine; selected: boolean; onDone: (value: Mine) => void; onSelect: () => void }) {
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

  const upload = (
    <>
      <Button variant='outline' size='lg' onClick={() => file.current?.click()} disabled={working || recording}>
        <Upload />
        上传音频
      </Button>
      <input ref={file} type='file' accept='audio/*' className='hidden' onChange={event => event.target.files?.[0] && send(event.target.files[0])} />
    </>
  )

  return (
    <div
      className={cn(
        'grid gap-3 rounded-xl border-2 border-dashed p-4 transition-colors',
        props.selected ? 'border-primary bg-primary/5' : 'border-border',
        props.mine && !props.selected && 'cursor-pointer hover:border-primary/50'
      )}
      onClick={() => props.mine && !props.selected && !recording && props.onSelect()}
    >
      {recording ? (
        <div className='flex flex-wrap items-center gap-3'>
          <Button variant='destructive' size='lg' onClick={stop}>
            <Square />
            停止录音
          </Button>
          <span className='flex items-center gap-2 tabular-nums'>
            <span className='size-2.5 animate-pulse rounded-full bg-destructive' />
            {seconds.toFixed(0)} 秒
          </span>
        </div>
      ) : working ? (
        <span className='flex items-center gap-2 text-muted-foreground'>
          <LoaderCircle className='size-4 animate-spin' />
          转写中
        </span>
      ) : props.mine ? (
        <>
          <div className='flex flex-wrap items-center gap-2'>
            <PlayButton file={props.mine.path} />
            <Badge variant={props.selected ? 'default' : 'outline'}>当场录的 · {props.mine.seconds.toFixed(1)} 秒</Badge>
            <div className='ml-auto flex gap-2'>
              <Button variant='outline' size='sm' onClick={start}>
                <RotateCcw />
                重录
              </Button>
              <Button variant='outline' size='sm' onClick={() => file.current?.click()}>
                <Upload />
                换一个文件
              </Button>
              <input ref={file} type='file' accept='audio/*' className='hidden' onChange={event => event.target.files?.[0] && send(event.target.files[0])} />
            </div>
          </div>
        </>
      ) : (
        <div className='flex flex-wrap items-center gap-3'>
          <Button variant='outline' size='lg' onClick={start}>
            <Mic />
            录一段别的声音
          </Button>
          {upload}
        </div>
      )}
      {error ? <p className='text-destructive'>{error}</p> : null}
    </div>
  )
}
