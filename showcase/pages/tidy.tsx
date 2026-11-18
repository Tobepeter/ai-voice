import { useState } from 'react'
import { DataState } from '@/components/data-state'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Item, ItemContent, ItemDescription, ItemGroup, ItemTitle } from '@/components/ui/item'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { useShowcase } from '@/lib/data'

type TidyCase = { id: string; input: string; expect: string; output: string; fails: string[]; fallback: boolean }
type TidySet = { key: string; title: string; categories: { key: string; name: string; rule: string; cases: TidyCase[] }[] }
type LongCase = { id: string; topic: string; input: string; output: string; fails: string[] }

// 口语整理：短句按类别看原话和整理后，长口述左右对照
export function TidyPage() {
  const { data, missing } = useShowcase<{ sets: TidySet[]; long: LongCase[] }>('tidy')
  if (!data) return <DataState missing={missing} />

  return (
    <Tabs defaultValue='short'>
      <TabsList>
        <TabsTrigger value='short'>短句</TabsTrigger>
        <TabsTrigger value='long'>长口述</TabsTrigger>
      </TabsList>
      <TabsContent value='short'>
        <Short sets={data.sets} />
      </TabsContent>
      <TabsContent value='long'>
        <Long items={data.long} />
      </TabsContent>
    </Tabs>
  )
}

function Short(props: { sets: TidySet[] }) {
  const [key, setKey] = useState(props.sets[0].key)
  const curr = props.sets.find(set => set.key === key) ?? props.sets[0]

  return (
    <div className='grid gap-4'>
      <ToggleGroup value={[curr.key]} onValueChange={value => value[0] && setKey(value[0])} variant='outline'>
        {props.sets.map(set => (
          <ToggleGroupItem key={set.key} value={set.key}>
            {set.title}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
      <ScrollArea className='h-[calc(100vh-15rem)]'>
        <div className='grid gap-4 pr-3 xl:grid-cols-2'>
          {curr.categories.map(category => (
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
      </ScrollArea>
    </div>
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
            <CardDescription>模拟识别结果：有标点、没有分段</CardDescription>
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
