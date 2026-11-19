import { DataState } from '@/components/data-state'
import { Badge } from '@/components/ui/badge'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { VerdictIcon } from '@/components/verdict-icon'
import type { Verdict } from '@/data/verdict'
import { useShowcase } from '@/lib/data'
import { fileUrl } from '@/lib/file'

type Result = { audio?: string; heard?: string; errors?: number; total?: number; similarity?: number; seconds?: number; audio_seconds?: number; rtf?: number; error?: string }
type EvalCase = { id: string; text: string; expect?: string; instruct?: string; prompt?: string; results: Record<string, Result> }
type EvalGroup = { key: string; name: string; look: string; cases: EvalCase[] }
type EvalModel = { key: string; name: string; load_seconds?: number }

// 评价来自 data/reports/tts-eval.md 的结论，还没人工听
const verdicts: Record<string, Verdict> = {
  qwen3: 'best',
  'qwen3-design': 'good',
  voxcpm2: 'good',
  omnivoice: 'ok',
  indextts: 'weak',
  'indextts-fp16': 'weak',
}

type EvalData = { models: EvalModel[]; groups: EvalGroup[] }

// TTS 横评：同一批用例，几个模型的错误率、和参考声音的相似度、速度
export function TtsSummary() {
  const { data, missing } = useShowcase<EvalData>('tts-eval')
  if (!data) return <DataState missing={missing} />
  if (!data.models.length) return <DataState missing />
  // 第二轮 CV3-Eval 的组单独一张表，不然一张表十几列
  const first = data.groups.filter(group => !group.key.startsWith('cv3-'))
  const second = data.groups.filter(group => group.key.startsWith('cv3-'))
  const has = (groups: EvalGroup[]) => (model: EvalModel) => groups.some(group => group.cases.some(item => item.results[model.key]))

  return (
    <>
      <Summary title='有比较意义的：第一轮，录音棚参考和自制用例' description='Seed-TTS-Eval 中文抽样（参考录音干净）加你的录音当参考的日常写法、长段落' models={data.models} groups={first} />
      {second.length ? (
        <Summary
          title='有比较意义的：第二轮，真实环境参考'
          description='CV3-Eval 抽样：参考录音来自网上和众包的真实录音，3–10 秒，有底噪；中文参考说英文按英文单词算错误率'
          models={data.models.filter(has(second))}
          groups={second}
        />
      ) : null}
    </>
  )
}

// 逐条听：按组切 Tab，每条几个模型并排；转回的文字只在有错时显示
export function TtsCases() {
  const { data, missing } = useShowcase<EvalData>('tts-eval')
  if (!data) return <DataState missing={missing} />
  if (!data.models.length) return <DataState missing />

  return (
    <Tabs defaultValue={data.groups[0].key}>
      <TabsList variant='line' className='flex-wrap justify-start group-data-horizontal/tabs:h-auto'>
        {data.groups.map(group => (
          <TabsTrigger key={group.key} value={group.key} className='flex-none'>
            {group.name}
          </TabsTrigger>
        ))}
      </TabsList>
      {data.groups.map(group => (
        <TabsContent key={group.key} value={group.key} className='grid gap-4'>
          <p className='text-muted-foreground'>听：{group.look}</p>
          {group.cases.map(item => (
            <Card key={item.id} size='sm'>
              <CardHeader>
                <CardTitle>{item.text}</CardTitle>
                {item.instruct || item.expect ? <CardDescription>{item.instruct ?? item.expect}</CardDescription> : null}
                {item.prompt ? (
                  <CardAction className='flex items-center gap-2'>
                    <Badge variant='outline'>参考</Badge>
                    <audio controls preload='none' src={fileUrl(item.prompt)} className='h-8 w-56' />
                  </CardAction>
                ) : null}
              </CardHeader>
              <CardContent>
                <Table>
                  <TableBody>
                    {data.models
                      .filter(model => item.results[model.key])
                      .map(model => {
                        const result = item.results[model.key]
                        return (
                          <TableRow key={model.key}>
                            <TableCell className='w-44 font-medium'>{model.name}</TableCell>
                            <TableCell className='w-64'>{result.audio ? <audio controls preload='none' src={fileUrl(result.audio)} className='h-8 w-60' /> : null}</TableCell>
                            <TableCell className='w-16'>
                              {result.error ? (
                                <Badge variant='destructive'>失败</Badge>
                              ) : (
                                <Badge variant={result.errors ? 'destructive' : 'secondary'}>{result.errors ? `错 ${result.errors}` : '对'}</Badge>
                              )}
                            </TableCell>
                            <TableCell className='w-20 tabular-nums'>{result.similarity != null ? `像 ${result.similarity.toFixed(2)}` : ''}</TableCell>
                            <TableCell className='whitespace-normal text-muted-foreground'>{result.error ?? (result.errors ? result.heard : '')}</TableCell>
                          </TableRow>
                        )
                      })}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          ))}
        </TabsContent>
      ))}
    </Tabs>
  )
}

// 每个模型每组：错误率（转回文字和原文比）、相似度（和参考录音）、RTF（生成耗时 / 音频时长，小于 1 比实时快）
function Summary(props: { title: string; description: string; models: EvalModel[]; groups: EvalGroup[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{props.title}</CardTitle>
        <CardDescription>{props.description}。格子里是错误率（相似度）：错误率是转回文字和原文比，越低越好；相似度和参考录音比，0.8 以上算像；「—」是不支持；RTF 小于 1 比实时快</CardDescription>
      </CardHeader>
      <CardContent>
        <ScrollArea>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>模型</TableHead>
                {props.groups.map(group => (
                  <TableHead key={group.key}>{group.name}</TableHead>
                ))}
                <TableHead>RTF</TableHead>
                <TableHead>加载</TableHead>
                <TableHead>评价</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {props.models.map(model => {
                const all = props.groups.flatMap(group => group.cases.map(item => item.results[model.key])).filter(result => result && !result.error)
                const rtf =
                  all.reduce((sum, result) => sum + result.seconds, 0) /
                  Math.max(
                    all.reduce((sum, result) => sum + result.audio_seconds, 0),
                    1e-6
                  )
                return (
                  <TableRow key={model.key}>
                    <TableCell className='font-medium'>{model.name}</TableCell>
                    {props.groups.map(group => (
                      <TableCell key={group.key}>
                        <GroupCell results={group.cases.map(item => item.results[model.key]).filter(Boolean)} />
                      </TableCell>
                    ))}
                    <TableCell className='tabular-nums'>{rtf.toFixed(2)}</TableCell>
                    <TableCell className='tabular-nums'>{model.load_seconds != null ? `${model.load_seconds.toFixed(0)} 秒` : '—'}</TableCell>
                    <TableCell>{verdicts[model.key] ? <VerdictIcon verdict={verdicts[model.key]} /> : '—'}</TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}

// 一个格子一行：错误率（相似度），有调用失败的再跟条数
function GroupCell(props: { results: Result[] }) {
  if (!props.results.length) return <span className='text-muted-foreground'>—</span>
  const ok = props.results.filter(result => !result.error)
  const errors = ok.reduce((sum, result) => sum + result.errors, 0)
  const total = ok.reduce((sum, result) => sum + result.total, 0)
  const sims = ok.map(result => result.similarity).filter(value => value != null)
  const failed = props.results.length - ok.length

  return (
    <span className='whitespace-nowrap tabular-nums'>
      {total ? `${((errors / total) * 100).toFixed(1)}%` : '—'}
      {sims.length ? <span className='text-muted-foreground'>（{(sims.reduce((a, b) => a + b, 0) / sims.length).toFixed(2)}）</span> : null}
      {failed ? <span className='text-muted-foreground'> · 失败 {failed}</span> : null}
    </span>
  )
}
