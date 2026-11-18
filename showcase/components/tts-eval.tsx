import { useState } from 'react'
import { DataState } from '@/components/data-state'
import { Badge } from '@/components/ui/badge'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { useShowcase } from '@/lib/data'
import { fileUrl } from '@/lib/file'

type Result = { audio?: string; heard?: string; errors?: number; total?: number; similarity?: number; seconds?: number; audio_seconds?: number; rtf?: number; error?: string }
type EvalCase = { id: string; text: string; expect?: string; instruct?: string; prompt?: string; results: Record<string, Result> }
type EvalGroup = { key: string; name: string; look: string; cases: EvalCase[] }
type EvalModel = { key: string; name: string; load_seconds?: number }

// TTS 横评：同一批用例，几个模型的错误率、和参考声音的相似度、速度；下面逐条并排试听
export function TtsEval() {
  const { data, missing } = useShowcase<{ models: EvalModel[]; groups: EvalGroup[] }>('tts-eval')
  const [key, setKey] = useState<string>()
  if (!data) return <DataState missing={missing} />
  if (!data.models.length) return <DataState missing />
  const curr = data.groups.find(group => group.key === key) ?? data.groups[0]

  return (
    <div className='grid gap-4'>
      <Summary models={data.models} groups={data.groups} />
      <div className='flex flex-wrap items-center gap-4'>
        <ToggleGroup value={[curr.key]} onValueChange={value => value[0] && setKey(value[0])} variant='outline'>
          {data.groups.map(group => (
            <ToggleGroupItem key={group.key} value={group.key}>
              {group.name}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
        <span className='text-sm text-muted-foreground'>{curr.look}</span>
      </div>
      <div className='grid gap-4'>
        {curr.cases.map(item => (
          <Card key={item.id} size='sm'>
            <CardHeader>
              <CardTitle>{item.text}</CardTitle>
              <CardDescription>{item.instruct ?? item.expect ?? item.id}</CardDescription>
              {item.prompt ? (
                <CardAction className='flex items-center gap-2'>
                  <Badge variant='outline'>参考录音</Badge>
                  <audio controls preload='none' src={fileUrl(item.prompt)} className='h-8 w-56' />
                </CardAction>
              ) : null}
            </CardHeader>
            <CardContent>
              <Table>
                <TableBody>
                  {data.models
                    .filter(model => item.results[model.key])
                    .map(model => {
                      const result = item.results[model.key]
                      return (
                        <TableRow key={model.key}>
                          <TableCell className='w-44 font-medium'>{model.name}</TableCell>
                          <TableCell className='w-64'>{result.audio ? <audio controls preload='none' src={fileUrl(result.audio)} className='h-8 w-60' /> : null}</TableCell>
                          <TableCell className='w-16'>
                            {result.error ? (
                              <Badge variant='destructive'>失败</Badge>
                            ) : (
                              <Badge variant={result.errors ? 'destructive' : 'secondary'}>{result.errors ? `错 ${result.errors}` : '对'}</Badge>
                            )}
                          </TableCell>
                          <TableCell className='w-24 tabular-nums'>{result.similarity != null ? `像 ${result.similarity.toFixed(2)}` : '—'}</TableCell>
                          <TableCell className='whitespace-normal text-muted-foreground'>{result.error ?? result.heard}</TableCell>
                        </TableRow>
                      )
                    })}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}

// 每个模型每组：错误率（转回文字和原文比）、相似度（和参考录音）、RTF（生成耗时 / 音频时长，小于 1 比实时快）
function Summary(props: { models: EvalModel[]; groups: EvalGroup[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>各模型分组结果</CardTitle>
        <CardDescription>错误率：生成的语音转回文字和原文比，越低越好；像：和参考录音的说话人相似度，0.8 以上算像；RTF：生成耗时除以音频时长，小于 1 比实时快</CardDescription>
      </CardHeader>
      <CardContent>
        <ScrollArea>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>模型</TableHead>
                {props.groups.map(group => (
                  <TableHead key={group.key}>{group.name}</TableHead>
                ))}
                <TableHead>RTF</TableHead>
                <TableHead>加载</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {props.models.map(model => {
                const all = props.groups.flatMap(group => group.cases.map(item => item.results[model.key])).filter(result => result && !result.error)
                const rtf =
                  all.reduce((sum, result) => sum + result.seconds, 0) /
                  Math.max(
                    all.reduce((sum, result) => sum + result.audio_seconds, 0),
                    1e-6
                  )
                return (
                  <TableRow key={model.key}>
                    <TableCell className='font-medium'>{model.name}</TableCell>
                    {props.groups.map(group => (
                      <TableCell key={group.key}>
                        <GroupCell results={group.cases.map(item => item.results[model.key]).filter(Boolean)} />
                      </TableCell>
                    ))}
                    <TableCell className='tabular-nums'>{rtf.toFixed(2)}</TableCell>
                    <TableCell className='tabular-nums'>{model.load_seconds != null ? `${model.load_seconds.toFixed(0)} 秒` : '—'}</TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}

function GroupCell(props: { results: Result[] }) {
  if (!props.results.length) return <span className='text-muted-foreground'>不支持</span>
  const ok = props.results.filter(result => !result.error)
  const errors = ok.reduce((sum, result) => sum + result.errors, 0)
  const total = ok.reduce((sum, result) => sum + result.total, 0)
  const sims = ok.map(result => result.similarity).filter(value => value != null)
  const failed = props.results.length - ok.length

  return (
    <div className='tabular-nums'>
      <div>{total ? `${((errors / total) * 100).toFixed(1)}%` : '—'}</div>
      <div className='text-muted-foreground'>
        {sims.length ? `像 ${(sims.reduce((a, b) => a + b, 0) / sims.length).toFixed(2)}` : ''}
        {failed ? ` · 失败 ${failed}` : ''}
      </div>
    </div>
  )
}
