import { Fragment, useState } from 'react'
import { PointsCard, SkippedCard } from '@/components/conclusion'
import { DataState } from '@/components/data-state'
import { DiffText } from '@/components/diff-text'
import { Badge } from '@/components/ui/badge'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { VerdictIcon } from '@/components/verdict-icon'
import { groups, type Group, type SttCase, type SttModel } from '@/data/stt'
import { sttFamilies, sttSkipped } from '@/data/stt-all'
import { sttPoints } from '@/data/overview'
import { useShowcase } from '@/lib/data'
import { fileUrl } from '@/lib/file'
import { cn } from '@/lib/utils'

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
        <Summary />
        <SkippedCard items={sttSkipped} />
        <PointsCard points={sttPoints} />
      </TabsContent>
      <TabsContent value='cases'>
        <Cases models={data.models} cases={data.cases} />
      </TabsContent>
    </Tabs>
  )
}

// 全部测过的配置按家族分组；每列最好的加粗，没测的显示「—」
function Summary() {
  const rows = sttFamilies.flatMap(family => family.rows)
  const best = (key: 'zh' | 'mixed' | 'en' | 'seconds' | 'memory') => Math.min(...rows.map(row => row[key] ?? Infinity))
  const tops = { zh: best('zh'), mixed: best('mixed'), en: best('en'), seconds: best('seconds'), memory: best('memory') }
  // 错误率和耗时统一一位小数，内存两位；加粗按原值比
  const cell = (value: number | null, top: number, unit: string, digits = 1) => (
    <TableCell className={cn('tabular-nums', value === top && 'font-semibold')}>{value == null ? '—' : `${value.toFixed(digits)}${unit}`}</TableCell>
  )

  return (
    <Card>
      <CardHeader>
        <CardTitle>全部测过的 {rows.length} 个配置</CardTitle>
        <CardDescription>同一批 96 条公开录音加 3 条纯静音，错误率越低越好，每列最好的加粗；「—」是没测；逐条听只放了前 3 个和托管的 2 个</CardDescription>
      </CardHeader>
      <CardContent>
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
            {sttFamilies.map(family => (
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
                    {cell(row.zh, tops.zh, '%')}
                    {cell(row.mixed, tops.mixed, '%')}
                    {cell(row.en, tops.en, '%')}
                    <TableCell className='tabular-nums'>{row.silence == null ? '—' : `${row.silence} / 3`}</TableCell>
                    {cell(row.seconds, tops.seconds, ' 秒')}
                    {cell(row.memory, tops.memory, ' GB', 2)}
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
