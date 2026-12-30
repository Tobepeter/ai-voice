import { ChevronRight } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { overview } from '@/data/overview'

// 总览：一件事一行，一屏看完；点一行进那一页
export function OverviewPage() {
  return (
    <Card>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>做什么</TableHead>
              <TableHead>现在用</TableHead>
              <TableHead>为什么</TableHead>
              <TableHead>还要知道</TableHead>
              <TableHead className='w-8' />
            </TableRow>
          </TableHeader>
          <TableBody>
            {overview.map(item => (
              <TableRow key={item.page} className='cursor-pointer' onClick={() => (location.hash = item.page)}>
                <TableCell>
                  <a href={`#${item.page}`}>{item.task}</a>
                </TableCell>
                <TableCell className='font-medium'>{item.name}</TableCell>
                <TableCell className='whitespace-normal'>{item.why}</TableCell>
                <TableCell className='whitespace-normal text-muted-foreground'>{item.next}</TableCell>
                <TableCell>
                  <ChevronRight className='size-4 text-muted-foreground' />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}
