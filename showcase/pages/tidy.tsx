import { useState } from 'react'
import { AsideCard, PickCard, PointsCard } from '@/components/conclusion'
import { VerdictIcon } from '@/components/verdict-icon'
import { DataState } from '@/components/data-state'
import { DiffText } from '@/components/diff-text'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Item, ItemContent, ItemDescription, ItemGroup, ItemTitle } from '@/components/ui/item'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import type { Run } from '@/data/stt'
import { tidyCategories, tidyModels, tidyPicks, tidyPoints, tidySkipped } from '@/data/overview'
import { useShowcase } from '@/lib/data'

type TidyCase = { id: string; input: string; expect: string; output: string; fails: string[]; fallback: boolean }
type TidySet = { key: string; title: string; categories: { key: string; name: string; rule: string; cases: TidyCase[] }[] }
type LongCase = { id: string; topic: string; input: string; output: string; fails: string[] }
type RuleCase = { input: string; output: string; expect: string; ok: boolean; rules: string[]; words: string[]; note: string; runs: Run[] }
type RuleGroup = { key: string; name: string; cases: RuleCase[] }

type TidyData = { sets: TidySet[]; long: LongCase[]; rules?: RuleGroup[] }

// 训练前后通过的条数，来自 postprocess 的完整流程评测
const scores = [
  { name: '通用短句', total: 42, base: 40, lora: 40 },
  { name: '啰嗦口语', total: 24, base: 16, lora: 20 },
  { name: '像请求的话', total: 10, base: 10, lora: 10 },
  { name: '长口述', total: 6, base: 3, lora: 3 },
]

// 口语整理：结论（怎么选、训练前后、要点）在前，短句、长口述、规则层的逐条在后
export function TidyPage() {
  const { data, missing } = useShowcase<TidyData>('tidy')
  if (!data) return <DataState missing={missing} />

  return (
    <Tabs defaultValue='summary'>
      <TabsList>
        <TabsTrigger value='summary'>结论</TabsTrigger>
        <TabsTrigger value='short'>短句</TabsTrigger>
        <TabsTrigger value='long'>长口述</TabsTrigger>
        {data.rules ? <TabsTrigger value='rules'>规则层</TabsTrigger> : null}
      </TabsList>
      <TabsContent value='summary' className='grid gap-4'>
        <PickCard title='怎么选' picks={tidyPicks} />
        <Card>
          <CardHeader>
            <CardTitle>训练前后通过的条数</CardTitle>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>用例</TableHead>
                  <TableHead>条数</TableHead>
                  <TableHead>4B 原模型</TableHead>
                  <TableHead>4B + LoRA</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {scores.map(score => (
                  <TableRow key={score.name}>
                    <TableCell className='font-medium'>{score.name}</TableCell>
                    <TableCell>{score.total}</TableCell>
                    <TableCell>{score.base}</TableCell>
                    <TableCell className={score.lora > score.base ? 'font-semibold' : ''}>{score.lora}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>有比较意义的模型</CardTitle>
            <CardDescription>早期把 42 条通用短句直接交给模型，没有切块、规则和兜底，看底子</CardDescription>
          </CardHeader>
          <CardContent>
            <Models models={tidyModels.filter(model => !model.ref)} />
          </CardContent>
        </Card>
        <AsideCard description='改口只收一半、把听写当成请求去回答，或者太大没跑（「—」）；下面是试过不用的做法' items={tidySkipped}>
          <Models models={tidyModels.filter(model => model.ref)} />
        </AsideCard>
        <PointsCard points={tidyPoints} />
      </TabsContent>
      <TabsContent value='short'>
        <Short sets={data.sets} />
      </TabsContent>
      <TabsContent value='long'>
        <Long items={data.long} />
      </TabsContent>
      {data.rules ? (
        <TabsContent value='rules'>
          <Rules groups={data.rules} />
        </TabsContent>
      ) : null}
    </Tabs>
  )
}

// 试过的模型：42 条通用短句直接交给模型，各类对了几条
function Models(props: { models: typeof tidyModels }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>模型</TableHead>
          <TableHead>提示</TableHead>
          <TableHead>总计 / 42</TableHead>
          {tidyCategories.map(category => (
            <TableHead key={category.name}>
              {category.name} / {category.total}
            </TableHead>
          ))}
          <TableHead>评价</TableHead>
          <TableHead>为什么</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {props.models.map(model => (
          <TableRow key={model.name}>
            <TableCell className='font-medium'>{model.name}</TableCell>
            <TableCell>{model.prompt}</TableCell>
            <TableCell className='tabular-nums'>{model.scores ? model.scores.reduce((a, b) => a + b, 0) : '—'}</TableCell>
            {tidyCategories.map((category, index) => (
              <TableCell key={category.name} className='tabular-nums'>
                {model.scores ? model.scores[index] : '—'}
              </TableCell>
            ))}
            <TableCell>
              <VerdictIcon verdict={model.verdict} />
            </TableCell>
            <TableCell className='min-w-56 whitespace-normal'>{model.why}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function Short(props: { sets: TidySet[] }) {
  return (
    <Tabs defaultValue={props.sets[0].key}>
      <TabsList variant='line'>
        {props.sets.map(set => (
          <TabsTrigger key={set.key} value={set.key}>
            {set.title}
          </TabsTrigger>
        ))}
      </TabsList>
      {props.sets.map(set => (
        <TabsContent key={set.key} value={set.key}>
          <div className='grid gap-4 xl:grid-cols-2'>
            {set.categories.map(category => (
              <Card key={category.key}>
                <CardHeader>
                  <CardTitle>{category.name}</CardTitle>
                  <CardDescription>{category.rule}</CardDescription>
                </CardHeader>
                <CardContent>
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>原话</TableHead>
                        <TableHead>整理后</TableHead>
                        <TableHead className='w-28'>结果</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {category.cases.map(item => (
                        <TableRow key={item.id}>
                          <TableCell className='whitespace-normal text-muted-foreground'>{item.input}</TableCell>
                          <TableCell className='whitespace-pre-wrap'>{item.output}</TableCell>
                          <TableCell className='whitespace-normal'>
                            <Outcome fails={item.fails} fallback={item.fallback} />
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>
      ))}
    </Tabs>
  )
}

function Long(props: { items: LongCase[] }) {
  const [id, setId] = useState(props.items[0]?.id)
  const curr = props.items.find(item => item.id === id) ?? props.items[0]

  return (
    <div className='grid gap-4 lg:grid-cols-[16rem_1fr]'>
      <ItemGroup className='gap-2'>
        {props.items.map(item => (
          <Item key={item.id} variant={item.id === curr.id ? 'muted' : 'outline'} size='sm' render={<button type='button' onClick={() => setId(item.id)} />}>
            <ItemContent>
              <ItemTitle>{item.topic}</ItemTitle>
              <ItemDescription>{item.input.length} 字</ItemDescription>
            </ItemContent>
          </Item>
        ))}
      </ItemGroup>
      <div className='grid gap-4 xl:grid-cols-2'>
        <Card>
          <CardHeader>
            <CardTitle>原话</CardTitle>
          </CardHeader>
          <CardContent className='text-muted-foreground'>{curr.input}</CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>整理后</CardTitle>
            <CardDescription>
              <Outcome fails={curr.fails} fallback={false} />
            </CardDescription>
          </CardHeader>
          <CardContent className='whitespace-pre-wrap'>{curr.output}</CardContent>
        </Card>
      </div>
    </div>
  )
}

// 规则层：不过模型，按 rules.yaml 一次套用全部规则；每组都有该改和不该改的用例，红色删掉、绿色新增
function Rules(props: { groups: RuleGroup[] }) {
  return (
    <Tabs defaultValue={props.groups[0].key}>
      <TabsList variant='line' className='flex-wrap justify-start group-data-horizontal/tabs:h-auto'>
        {props.groups.map(group => (
          <TabsTrigger key={group.key} value={group.key} className='flex-none'>
            {group.name}
          </TabsTrigger>
        ))}
      </TabsList>
      {props.groups.map(group => (
        <TabsContent key={group.key} value={group.key}>
          <Card>
            <CardHeader>
              <CardDescription>
                {group.cases.filter(item => item.ok).length} / {group.cases.length} 条通过
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>原文</TableHead>
                    <TableHead>规则处理后</TableHead>
                    <TableHead>说明</TableHead>
                    <TableHead className='w-24'>结果</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {group.cases.map((item, index) => (
                    <TableRow key={index}>
                      <TableCell className='whitespace-pre-wrap text-muted-foreground'>{item.input}</TableCell>
                      <TableCell className='whitespace-pre-wrap'>
                        <DiffText runs={item.runs} />
                      </TableCell>
                      <TableCell className='whitespace-normal text-muted-foreground'>
                        {[item.words.length ? `词表：${item.words.join('、')}` : '', item.note, item.rules.length ? '' : '没有改动'].filter(Boolean).join(' · ')}
                      </TableCell>
                      <TableCell className='whitespace-normal'>{item.ok ? <Badge variant='secondary'>通过</Badge> : <Badge variant='destructive'>期望：{item.expect}</Badge>}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>
      ))}
    </Tabs>
  )
}

// 检查结果：残留口头禅、漏了必须有的词，或者重合度太低退回原文
function Outcome(props: { fails: string[]; fallback: boolean }) {
  if (props.fallback) return <Badge variant='outline'>退回原文</Badge>
  if (!props.fails.length) return <Badge variant='secondary'>通过</Badge>
  return (
    <span className='flex flex-wrap gap-1'>
      {props.fails.map(fail => (
        <Badge key={fail} variant='destructive'>
          {fail}
        </Badge>
      ))}
    </span>
  )
}
