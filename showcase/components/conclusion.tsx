import type { ReactNode } from 'react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { VerdictIcon } from '@/components/verdict-icon'
import type { Pick, Point } from '@/data/overview'

// 怎么选：什么时候用哪个、长处短板、速度内存、评价
export function PickCard(props: { title: string; description?: string; picks: Pick[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{props.title}</CardTitle>
        {props.description ? <CardDescription>{props.description}</CardDescription> : null}
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className='w-28'>什么时候用</TableHead>
              <TableHead>方案</TableHead>
              <TableHead>长处</TableHead>
              <TableHead>短板</TableHead>
              <TableHead>速度</TableHead>
              <TableHead>内存</TableHead>
              <TableHead>评价</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {props.picks.map(pick => (
              <TableRow key={pick.name}>
                <TableCell>
                  <Badge variant={pick.verdict === 'weak' ? 'outline' : pick.role === '默认' || pick.role === '现在' ? 'default' : 'secondary'}>{pick.role}</Badge>
                </TableCell>
                <TableCell className='font-medium'>{pick.name}</TableCell>
                <TableCell className='min-w-48 whitespace-normal'>{pick.pros}</TableCell>
                <TableCell className='min-w-56 whitespace-normal'>{pick.cons}</TableCell>
                <TableCell>{pick.speed}</TableCell>
                <TableCell>{pick.memory}</TableCell>
                <TableCell>
                  <VerdictIcon verdict={pick.verdict} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}

// 要点：加粗的一句判断 + 冒号后的理由
export function PointsCard(props: { points: Point[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>要点</CardTitle>
      </CardHeader>
      <CardContent>
        <ul className='grid list-disc gap-2 pl-5'>
          {props.points.map(point => (
            <li key={point.lead}>
              <strong>{point.lead}</strong>：{point.text}
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  )
}

// 第二块：没有比较意义的。可选先放一张表（测过但差一截、重复或只跑了几条），再列没进表的名单和原因
export function AsideCard(props: { description?: string; items?: { name: string; why: string }[]; children?: ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>没有比较意义的</CardTitle>
        {props.description ? <CardDescription>{props.description}</CardDescription> : null}
      </CardHeader>
      <CardContent className='grid gap-4'>
        {props.children}
        {props.items?.length ? (
          <ul className='grid list-disc gap-2 pl-5'>
            {props.items.map(item => (
              <li key={item.name}>
                <strong>{item.name}</strong>：{item.why}
              </li>
            ))}
          </ul>
        ) : null}
      </CardContent>
    </Card>
  )
}
