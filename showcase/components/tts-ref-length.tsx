import { Fragment } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useShowcase } from '@/lib/data'
import { cn } from '@/lib/utils'

type Cell = { errors: number; total: number; similarity: number | null; rtf: number; actual: number; sentences: number }
type Row = { model: string; name: string; speaker: string; label: string; cells: Record<string, Cell> }

// 参考录音录多长：同一个人、同样 5 句话，参考取几档秒数；每行最像的那档加粗
export function TtsRefLength() {
  const { data } = useShowcase<{ lengths: number[]; rows: Row[] }>('tts-ref-length')
  if (!data?.rows.length) return null
  const models = [...new Set(data.rows.map(row => row.model))]

  return (
    <Card>
      <CardHeader>
        <CardTitle>有比较意义的：参考录音录多长</CardTitle>
        <CardDescription>AISHELL-3 一位女声、一位男声，参考录音拼成几档秒数，读同样 5 句话；相似度和这个人没进参考的另外 10 句比。格子里是错误率（相似度），每行最像的加粗。OmniVoice 会把超过 20 秒的参考自己截到 15 秒，文字却没跟着截，所以那两格读出来是乱的</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>模型</TableHead>
              <TableHead>说话人</TableHead>
              {data.lengths.map(length => (
                <TableHead key={length}>{length} 秒</TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {models.map(model => (
              <Fragment key={model}>
                {data.rows
                  .filter(row => row.model === model)
                  .map((row, index) => {
                    const top = Math.max(...Object.values(row.cells).map(cell => cell.similarity ?? 0))
                    return (
                      <TableRow key={row.speaker}>
                        <TableCell className='font-medium'>{index === 0 ? row.name : ''}</TableCell>
                        <TableCell>{row.label}</TableCell>
                        {data.lengths.map(length => {
                          const cell = row.cells[String(length)]
                          return (
                            <TableCell key={length} className='whitespace-nowrap tabular-nums'>
                              {cell ? (
                                <>
                                  {((cell.errors / Math.max(cell.total, 1)) * 100).toFixed(1)}%
                                  <span className={cn('text-muted-foreground', cell.similarity === top && 'font-semibold text-foreground')}>（{cell.similarity?.toFixed(2) ?? '—'}）</span>
                                </>
                              ) : (
                                '—'
                              )}
                            </TableCell>
                          )
                        })}
                      </TableRow>
                    )
                  })}
              </Fragment>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}
