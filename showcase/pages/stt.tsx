import { useState } from 'react'
import { PointsCard } from '@/components/conclusion'
import { DataState } from '@/components/data-state'
import { DiffText } from '@/components/diff-text'
import { Badge } from '@/components/ui/badge'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { VerdictIcon } from '@/components/verdict-icon'
import { groups, modelNotes, type Group, type SttCase, type SttModel } from '@/data/stt'
import { sttPoints } from '@/data/overview'
import { useShowcase } from '@/lib/data'
import { fileUrl } from '@/lib/file'

// 语音识别：结论（固定集错误率、速度、内存、要点）在前，逐条听在后
export function SttPage() {
  const { data, missing } = useShowcase<{ models: SttModel[]; cases: SttCase[] }>('stt')
  if (!data) return <DataState missing={missing} />

  return (
    <Tabs defaultValue='summary'>
      <TabsList>
        <TabsTrigger value='summary'>结论</TabsTrigger>
        <TabsTrigger value='cases'>逐条听</TabsTrigger>
      </TabsList>
      <TabsContent value='summary' className='grid gap-4'>
        <Summary models={data.models} />
        <PointsCard points={sttPoints} />
      </TabsContent>
      <TabsContent value='cases'>
        <Cases models={data.models} cases={data.cases} />
      </TabsContent>
    </Tabs>
  )
}

function Summary(props: { models: SttModel[] }) {
  const best = Object.fromEntries(groups.map(group => [group.key, Math.min(...props.models.map(model => rate(model, group.key)))]))

  return (
    <Card>
      <CardHeader>
        <CardTitle>固定集错误率</CardTitle>
        <CardDescription>96 条公开录音加 3 条纯静音，越低越好；纯静音是不过 VAD 时编出字的条数，实际用时 stt 会先滤掉</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>模型</TableHead>
              <TableHead>在哪跑</TableHead>
              {groups.map(group => (
                <TableHead key={group.key}>{group.label}</TableHead>
              ))}
              <TableHead>100 条耗时</TableHead>
              <TableHead>内存</TableHead>
              <TableHead>问题</TableHead>
              <TableHead>评价</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {props.models.map(model => {
              const note = modelNotes[model.key]
              return (
                <TableRow key={model.key}>
                  <TableCell className='font-medium'>{model.name}</TableCell>
                  <TableCell>{model.note}</TableCell>
                  {groups.map(group => (
                    <TableCell key={group.key} className={rate(model, group.key) === best[group.key] ? 'font-semibold' : ''}>
                      {format(model, group.key)}
                    </TableCell>
                  ))}
                  <TableCell>{note?.speed ?? '—'}</TableCell>
                  <TableCell>{note?.memory ?? '—'}</TableCell>
                  <TableCell className='whitespace-normal'>{note?.issue ?? '—'}</TableCell>
                  <TableCell>{note ? <VerdictIcon verdict={note.verdict} /> : null}</TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}

function Cases(props: { models: SttModel[]; cases: SttCase[] }) {
  const [group, setGroup] = useState<Group>('mixed')
  const [onlyErrors, setOnlyErrors] = useState(true)
  const qwenFirst = (a: SttCase, b: SttCase) => (b.results.qwen?.errors ?? 0) - (a.results.qwen?.errors ?? 0)
  const shown = props.cases.filter(item => item.group === group && (!onlyErrors || Object.values(item.results).some(result => result.errors))).sort(qwenFirst)

  return (
    <div className='grid gap-4'>
      <div className='flex flex-wrap items-center gap-4'>
        <Tabs value={group} onValueChange={value => setGroup(value as Group)}>
          <TabsList variant='line'>
            {groups.map(item => (
              <TabsTrigger key={item.key} value={item.key}>
                {item.label}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
        <ToggleGroup value={[onlyErrors ? 'errors' : 'all']} onValueChange={value => value[0] && setOnlyErrors(value[0] === 'errors')} variant='outline'>
          <ToggleGroupItem value='errors'>只看有人错的</ToggleGroupItem>
          <ToggleGroupItem value='all'>全部</ToggleGroupItem>
        </ToggleGroup>
        <span className='text-sm text-muted-foreground'>{shown.length} 条</span>
      </div>
      <ScrollArea className='h-[calc(100vh-12rem)]'>
        <div className='grid gap-4 pr-3 xl:grid-cols-2'>
          {shown.map(item => (
            <Card key={item.id} size='sm'>
              <CardHeader>
                <CardTitle>{item.reference || '（纯静音）'}</CardTitle>
                <CardDescription>{item.seconds.toFixed(1)} 秒</CardDescription>
                <CardAction>
                  <audio controls preload='none' src={fileUrl(item.audio)} className='h-8 w-56' />
                </CardAction>
              </CardHeader>
              <CardContent>
                <Table>
                  <TableBody>
                    {props.models.map(model => {
                      const result = item.results[model.key]
                      return (
                        <TableRow key={model.key}>
                          <TableCell className='w-44 font-medium'>{model.name}</TableCell>
                          <TableCell className='w-16'>
                            <Badge variant={result.errors ? 'destructive' : 'secondary'}>{result.errors ? `错 ${result.errors}` : '对'}</Badge>
                          </TableCell>
                          <TableCell className='whitespace-normal'>
                            <DiffText runs={result.runs} text={result.text} />
                          </TableCell>
                        </TableRow>
                      )
                    })}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          ))}
        </div>
      </ScrollArea>
    </div>
  )
}

function rate(model: SttModel, group: Group) {
  const score = model.scores[group]
  return score.total ? score.errors / score.total : 0
}

function format(model: SttModel, group: Group) {
  const score = model.scores[group]
  if (group === 'silence') return score.errors ? `编了 ${score.errors} / ${score.total}` : '全部为空'
  return `${(rate(model, group) * 100).toFixed(2)}%`
}
