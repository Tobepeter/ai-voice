import { Section } from '@/components/conclusion'
import { DataState } from '@/components/data-state'
import { PlayButton } from '@/components/play-button'
import { Badge } from '@/components/ui/badge'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useShowcase } from '@/lib/data'

type Result = { audio?: string; heard?: string; errors?: number; total?: number; similarity?: number; seconds?: number; audio_seconds?: number; rtf?: number; error?: string }
type EvalCase = { id: string; text: string; expect?: string; instruct?: string; prompt?: string; results: Record<string, Result> }
type EvalGroup = { key: string; name: string; look: string; cases: EvalCase[] }
type EvalModel = { key: string; name: string }

type EvalData = { models: EvalModel[]; groups: EvalGroup[] }

const cellTip = '格子里是错误率和相似度：错误率是转回文字和原文比，越低越好；相似度和参考录音比，0.8 以上算像。RTF 小于 1 比实时快'

// 各组成绩：干净参考一张、有底噪的参考一张；声音设计没有参考录音，只在逐条听里
export function TtsSummary() {
  const { data, missing } = useShowcase<EvalData>('tts-eval')
  if (!data?.models.length) return <DataState missing={missing || !!data} />
  const models = data.models.filter(model => model.key !== 'qwen3-design')
  const clean = data.groups.filter(group => !group.key.startsWith('cv3-') && group.key !== 'design')
  const noisy = data.groups.filter(group => group.key.startsWith('cv3-'))

  return (
    <>
      <Summary title='参考录音干净时' tip={`Seed-TTS-Eval 中文抽样，日常写法和长段落用 AISHELL-3 女声当参考。${cellTip}`} models={models} groups={clean} />
      {noisy.length ? <Summary title='参考录音有底噪时' tip={`CV3-Eval 抽样，参考录音来自网上和众包，3–10 秒。${cellTip}`} models={models} groups={noisy} /> : null}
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
                    <PlayButton file={item.prompt}>参考</PlayButton>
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
                            <TableCell className='w-10'>{result.audio ? <PlayButton file={result.audio} /> : null}</TableCell>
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

function Summary(props: { title: string; tip: string; models: EvalModel[]; groups: EvalGroup[] }) {
  return (
    <Section title={props.title} tip={props.tip}>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>模型</TableHead>
            {props.groups.map(group => (
              <TableHead key={group.key}>{group.name}</TableHead>
            ))}
            <TableHead>RTF</TableHead>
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
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
    </Section>
  )
}

// 一个格子一行：错误率 相似度，有调用失败的再跟条数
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
      {sims.length ? <span className='text-muted-foreground'> {(sims.reduce((a, b) => a + b, 0) / sims.length).toFixed(2)}</span> : null}
      {failed ? <span className='text-muted-foreground'> · 失败 {failed}</span> : null}
    </span>
  )
}
