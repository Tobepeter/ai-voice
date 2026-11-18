import { useState } from 'react'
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
import { useShowcase } from '@/lib/data'
import { fileUrl } from '@/lib/file'

// 识别对比：结论（固定集错误率、速度、内存）和逐条（听录音、看每个模型错在哪）分开
export function SttPage() {
  const { data, missing } = useShowcase<{ models: SttModel[]; cases: SttCase[] }>('stt')
  if (!data) return <DataState missing={missing} />

  return (
    <Tabs defaultValue='summary'>
      <TabsList>
        <TabsTrigger value='summary'>结论</TabsTrigger>
        <TabsTrigger value='cases'>逐条</TabsTrigger>
      </TabsList>
      <TabsContent value='summary' className='grid gap-4'>
        <Summary models={data.models} />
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
    <>
      <Card>
        <CardHeader>
          <CardTitle>固定集错误率</CardTitle>
          <CardDescription>公开数据集 96 条有参考的录音加 3 条纯静音，同一套计分，越低越好；纯静音是模型自己编出文字的条数</CardDescription>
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
      <Card>
        <CardHeader>
          <CardTitle>要点</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className='grid list-disc gap-2 pl-5'>
            <li>
              <strong>日常用 Qwen</strong>：中英夹杂最准，纯静音不编字，100 条 19 秒，比 Nano 快 5 倍；你朗读体验下来也觉得它最好
            </li>
            <li>
              <strong>中文要更准换 Nano</strong>：565 个字少错 7 个，但慢、占 6 GB 内存、要装 torch，独立版没带
            </li>
            <li>
              <strong>Whisper 不用</strong>：给了中文提示会把英文句子翻成中文，纯静音全部编出「请不吝点赞订阅」
            </li>
            <li>
              <strong>纯静音一列是模型的原始输出</strong>：stt 先过 VAD，没人声的段根本不送进模型，所以实际用时都是空的
            </li>
            <li>英文分母只有 340 个词，差一两个词不算谁更好</li>
          </ul>
        </CardContent>
      </Card>
    </>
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
        <ToggleGroup value={[group]} onValueChange={value => value[0] && setGroup(value[0] as Group)} variant='outline'>
          {groups.map(item => (
            <ToggleGroupItem key={item.key} value={item.key}>
              {item.label}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
        <ToggleGroup value={[onlyErrors ? 'errors' : 'all']} onValueChange={value => value[0] && setOnlyErrors(value[0] === 'errors')} variant='outline'>
          <ToggleGroupItem value='errors'>只看有人错的</ToggleGroupItem>
          <ToggleGroupItem value='all'>全部</ToggleGroupItem>
        </ToggleGroup>
        <span className='text-sm text-muted-foreground'>{shown.length} 条，按 Qwen 错的字数从多到少</span>
      </div>
      <ScrollArea className='h-[calc(100vh-15rem)]'>
        <div className='grid gap-4 pr-3 xl:grid-cols-2'>
          {shown.map(item => (
            <Card key={item.id} size='sm'>
              <CardHeader>
                <CardTitle>{item.reference || '（纯静音）'}</CardTitle>
                <CardDescription>
                  {item.id} · {item.seconds.toFixed(1)} 秒
                </CardDescription>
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
