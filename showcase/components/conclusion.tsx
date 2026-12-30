import type { ReactNode } from 'react'
import { CircleHelp } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import type { Pick } from '@/data/overview'

// 问号：测法、口径这类说明只在悬停时出现
export function Tip(props: { children: ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger render={<CircleHelp className='size-4 text-muted-foreground' />} />
      <TooltipContent className='max-w-80'>{props.children}</TooltipContent>
    </Tooltip>
  )
}

// 一张卡：标题 + 可选的问号 + 内容，各页都用它，标题写法才一致
export function Section(props: { title: string; tip?: ReactNode; children: ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className='flex items-center gap-1.5'>
          {props.title}
          {props.tip ? <Tip>{props.tip}</Tip> : null}
        </CardTitle>
      </CardHeader>
      <CardContent>{props.children}</CardContent>
    </Card>
  )
}

// 用哪个：最多三行，每行一句话说清为什么
export function Picks(props: { picks: Pick[]; tip?: ReactNode }) {
  return (
    <Section title='用哪个' tip={props.tip}>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className='w-24' />
            <TableHead>方案</TableHead>
            <TableHead>为什么</TableHead>
            <TableHead>速度</TableHead>
            <TableHead>内存</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {props.picks.map(pick => (
            <TableRow key={pick.name}>
              <TableCell>
                <Badge variant={pick.role === '现在用' ? 'default' : pick.role.startsWith('不') ? 'outline' : 'secondary'}>{pick.role}</Badge>
              </TableCell>
              <TableCell className='font-medium'>{pick.name}</TableCell>
              <TableCell className='whitespace-normal'>{pick.why}</TableCell>
              <TableCell>{pick.speed}</TableCell>
              <TableCell>{pick.memory}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Section>
  )
}

// 没进对比表的：名字 + 原因
export function Skipped(props: { title?: string; items: { name: string; why: string }[] }) {
  return (
    <Section title={props.title ?? '没进对比的'}>
      <Table>
        <TableBody>
          {props.items.map(item => (
            <TableRow key={item.name}>
              <TableCell className='w-64 font-medium whitespace-normal'>{item.name}</TableCell>
              <TableCell className='whitespace-normal text-muted-foreground'>{item.why}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Section>
  )
}
