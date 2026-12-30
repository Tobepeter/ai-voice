import { Fragment, useState } from 'react'
import { AsideCard, PointsCard } from '@/components/conclusion'
import { DataState } from '@/components/data-state'
import { DiffText } from '@/components/diff-text'
import { PlayButton } from '@/components/play-button'
import { Badge } from '@/components/ui/badge'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { VerdictIcon } from '@/components/verdict-icon'
import { groups, sizeVerdicts, type Group, type SizeCase, type SizeVerdict, type SttCase, type SttModel } from '@/data/stt'
import { sttFamilies, sttSkipped, type SttRow } from '@/data/stt-all'
import { sttPoints } from '@/data/overview'
import { useShowcase } from '@/lib/data'
import { cn } from '@/lib/utils'

// 语音识别：结论（固定集错误率、速度、内存、要点）在前，逐条听在后
export function SttPage() {
  const { data, missing } = useShowcase<{ models: SttModel[]; cases: SttCase[] }>('stt')
  if (!data) return <DataState missing={missing} />

  return (
    <Tabs defaultValue='summary'>
      <TabsList>
        <TabsTrigger value='summary'>结论</TabsTrigger>
        <TabsTrigger value='size'>0.6B 和 1.7B</TabsTrigger>
        <TabsTrigger value='cases'>逐条听</TabsTrigger>
      </TabsList>
      <TabsContent value='summary' className='grid gap-4'>
        <Summary />
        <PointsCard points={sttPoints} />
      </TabsContent>
      <TabsContent value='size'>
        <SizeCases />
      </TabsContent>
      <TabsContent value='cases'>
        <Cases models={data.models} cases={data.cases} />
      </TabsContent>
    </Tabs>
  )
}

type Key = 'zh' | 'mixed' | 'en' | 'seconds' | 'memory'

// 结论分两块：能拿来比的配置一张表（每列最好的加粗），没有比较意义的另一张表加没测的名单
function Summary() {
  const all = sttFamilies.flatMap(family => family.rows)
  const compared = sttFamilies.map(family => ({ ...family, rows: family.rows.filter(row => !row.ref) }))
  const others = sttFamilies.map(family => ({ ...family, rows: family.rows.filter(row => row.ref) }))
  const rows = compared.flatMap(family => family.rows)
  const best = (key: Key) => Math.min(...rows.map(row => row[key] ?? Infinity))
  const tops = { zh: best('zh'), mixed: best('mixed'), en: best('en'), seconds: best('seconds'), memory: best('memory') }

  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle>有比较意义的 {rows.length} 个</CardTitle>
          <CardDescription>同一批 96 条公开录音加 3 条纯静音，错误率越低越好，每列最好的加粗；「—」是托管服务没有这项</CardDescription>
        </CardHeader>
        <CardContent>
          <SttTable families={compared} tops={tops} />
        </CardContent>
      </Card>
      <AsideCard description={`测过但没有比较意义的 ${all.length - rows.length} 个：同一个模型的慢版本、明显差一截，或只跑了几条；下面是没装来测的`} items={sttSkipped}>
        <SttTable families={others} />
      </AsideCard>
    </>
  )
}

// 错误率和耗时统一一位小数，内存两位；给了 tops 才加粗，按原值比
function SttTable(props: { families: typeof sttFamilies; tops?: Record<Key, number> }) {
  const cell = (row: SttRow, key: Key, unit: string, digits = 1) => {
    const value = row[key]
    return <TableCell className={cn('tabular-nums', value === props.tops?.[key] && 'font-semibold')}>{value == null ? '—' : `${value.toFixed(digits)}${unit}`}</TableCell>
  }

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>方案</TableHead>
          <TableHead>在哪跑</TableHead>
          <TableHead>中文朗读</TableHead>
          <TableHead>中英夹杂</TableHead>
          <TableHead>英文朗读</TableHead>
          <TableHead>静音编字</TableHead>
          <TableHead>100 条耗时</TableHead>
          <TableHead>内存</TableHead>
          <TableHead>评价</TableHead>
          <TableHead>为什么</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {props.families
          .filter(family => family.rows.length)
          .map(family => (
            <Fragment key={family.name}>
              <TableRow className='bg-muted/50 hover:bg-muted/50'>
                <TableCell colSpan={10} className='font-medium text-muted-foreground'>
                  {family.name}
                </TableCell>
              </TableRow>
              {family.rows.map(row => (
                <TableRow key={`${family.name}/${row.name}`}>
                  <TableCell className='font-medium'>{row.name}</TableCell>
                  <TableCell>{row.where}</TableCell>
                  {cell(row, 'zh', '%')}
                  {cell(row, 'mixed', '%')}
                  {cell(row, 'en', '%')}
                  <TableCell className='tabular-nums'>{row.silence == null ? '—' : `${row.silence} / 3`}</TableCell>
                  {cell(row, 'seconds', ' 秒')}
                  {cell(row, 'memory', ' GB', 2)}
                  <TableCell>
                    <VerdictIcon verdict={row.verdict} />
                  </TableCell>
                  <TableCell className='min-w-56 whitespace-normal'>{row.why}</TableCell>
                </TableRow>
              ))}
            </Fragment>
          ))}
      </TableBody>
    </Table>
  )
}

// 真人录音：只列两个模型写得不一样的句子，先看 AI 拿不准的
function SizeCases() {
  const { data, missing } = useShowcase<{ total: number; cases: SizeCase[] }>('stt-size')
  const [verdict, setVerdict] = useState<SizeVerdict>('unsure')
  if (!data) return <DataState missing={missing} />

  return (
    <div className='grid gap-4'>
      <ToggleGroup value={[verdict]} onValueChange={value => value[0] && setVerdict(value[0] as SizeVerdict)} variant='outline'>
        {sizeVerdicts.map(item => (
          <ToggleGroupItem key={item.key} value={item.key}>
            {item.label} {data.cases.filter(row => row.verdict === item.key).length}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
      <Card>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className='w-12' />
                <TableHead className='w-1/2'>0.6B</TableHead>
                <TableHead className='w-1/2'>1.7B</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.cases
                .filter(row => row.verdict === verdict)
                .map(row => (
                  <TableRow key={row.id}>
                    <TableCell>
                      <PlayButton file={row.audio} />
                    </TableCell>
                    {[0, 1].map(side => (
                      <TableCell key={side} className='whitespace-normal'>
                        {row.runs.map((run, index) => (run[2] ? <mark key={index}>{run[side]}</mark> : <span key={index}>{run[side]}</span>))}
                      </TableCell>
                    ))}
                  </TableRow>
                ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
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
                <CardAction>
                  <PlayButton file={item.audio} />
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
