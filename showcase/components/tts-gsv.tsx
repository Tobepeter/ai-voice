import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useShowcase } from '@/lib/data'
import { cn } from '@/lib/utils'

type Row = { key: string; name: string; errors: number; total: number; similarity: number; rtf: number }

// 训练专属声线：GPT-SoVITS 训练前后，和另外三家用同一段 10 秒参考比；最像的加粗
export function TtsGsv() {
  const { data } = useShowcase<{ rows: Row[] }>('tts-gsv')
  if (!data?.rows.length) return null
  const top = Math.max(...data.rows.map(row => row.similarity))

  return (
    <Card>
      <CardHeader>
        <CardTitle>有比较意义的：训练专属声线</CardTitle>
        <CardDescription>
          GPT-SoVITS 用 AISHELL-3 女声 63 秒录音训练（Mac 只能用 CPU，约 23 分钟）；五家都用同一段 10 秒参考读同样 5 句，相似度和这个人没进训练、没进参考的另外 10 句比。RTF 这轮机器负载高，只看方向
        </CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>模型</TableHead>
              <TableHead>错误率</TableHead>
              <TableHead>相似度</TableHead>
              <TableHead>RTF</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.rows.map(row => (
              <TableRow key={row.key}>
                <TableCell className='font-medium'>{row.name}</TableCell>
                <TableCell className='tabular-nums'>{((row.errors / Math.max(row.total, 1)) * 100).toFixed(1)}%</TableCell>
                <TableCell className={cn('tabular-nums', row.similarity === top && 'font-semibold')}>{row.similarity.toFixed(2)}</TableCell>
                <TableCell className='tabular-nums'>{row.rtf.toFixed(2)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}
