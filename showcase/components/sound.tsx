import type { ReactNode } from 'react'
import { CircleHelp } from 'lucide-react'
import { DataState } from '@/components/data-state'
import { PlayButton } from '@/components/play-button'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { VerdictIcon } from '@/components/verdict-icon'
import { escName, soundVerdicts } from '@/data/sound'
import { useShowcase } from '@/lib/data'
import { groupBy } from '@/lib/utils'

type Made = {
  group: string
  group_name: string
  id: string
  want: string
  expect: string
  made: boolean
  file?: string
  sound?: string
  unknown?: string[]
  on_topic?: boolean
  self_verdict?: string
  heard_as?: string[]
}
type Judged = { query: string; verdict: string; z: number }
type Hit = { start: number; end: number; kind: 'target' | 'other' | 'bed'; cat: string }
type Listen = {
  match?: { rate: Record<'right' | 'near' | 'far', number>; n: number; clips: { file: string; cat: string; right: Judged; near: Judged; far: Judged }[] }
  rank?: { top1: number; n: number; misses: { cat: string; file: string; pos: number | null }[] }
  find?: { top1: number; top3: number; n: number; cases: { file: string; bed: string; target: string; hits: Hit[] }[] }
  realness?: { acc: number; n: number; real_ok: number; made_ok: number; rows: { cat: string; truth: 'real' | 'made'; file: string; p_real: number }[] }
  describe?: { cat: string; file: string; summary: string; top: string[]; audioset: string[] }[]
}
type PickItem = { code: string; file: string; rank: number; verdict: string; z: number; dur: number; like: string[]; p_real: number }
type Pick = { animal: string; name: string; say: string; made: { sound: string; unknown: string[] }; items: PickItem[]; pick: string; tobe?: string | null }
type Sound = { make: Made[]; listen: Listen; pick: Pick[] }

const yes = (verdict: string) => verdict === 'strong' || verdict === 'plausible'
const pct = (value: number) => `${Math.round(value * 100)}%`
const verdictZh: Record<string, string> = { strong: '是', plausible: '像', weak: '有点像', 'no match': '不是' }

export function useSound() {
  return useShowcase<Sound>('sound')
}

// 问号：说明只在悬停时出现
function Tip(props: { children: ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger render={<CircleHelp className='size-3.5 text-muted-foreground' />} />
      <TooltipContent className='max-w-80'>{props.children}</TooltipContent>
    </Tooltip>
  )
}

// 结论：一行一项能力，成绩 + 评价，测法在问号里
export function SoundSummary() {
  const { data, missing } = useSound()
  if (!data) return <DataState missing={missing} />
  const { make, listen } = data
  const en = make.filter(m => m.group !== 'zh' && m.group !== 'absent')
  const zh = make.filter(m => m.group === 'zh')
  const absent = make.filter(m => m.group === 'absent')
  const madeOk = en.filter(m => m.on_topic).length
  const selfYes = en.filter(m => m.on_topic && m.self_verdict && yes(m.self_verdict)).length

  const rows: { key: string; group: string; name: string; score: ReactNode }[] = [
    { key: 'made', group: '做', name: '照英文描述做', score: `${madeOk} / ${en.length} 对题` },
    { key: 'zh', group: '做', name: '照中文描述做', score: `${zh.filter(m => m.on_topic).length} / ${zh.length}` },
    { key: 'absent', group: '做', name: '库里没有时', score: `${absent.filter(m => !m.made).length} / ${absent.length} 说做不了` },
    { key: 'self', group: '做', name: '做完自己听', score: `${selfYes} / ${madeOk} 判对` },
  ]
  if (listen.match) {
    rows.push(
      { key: 'right', group: '听', name: '是不是 X：对的', score: `${pct(listen.match.rate.right)} 认出` },
      { key: 'near', group: '听', name: '是不是 X：易混的', score: `${pct(listen.match.rate.near)} 误认` },
      { key: 'far', group: '听', name: '是不是 X：不相干', score: `${pct(listen.match.rate.far)} 误认` }
    )
  }
  if (listen.rank) rows.push({ key: 'rank', group: '听', name: '不同类里挑', score: `${pct(listen.rank.top1)} 挑对` })
  if (data.pick.length) {
    const judged = data.pick.filter(p => p.tobe)
    const score = judged.length ? `${judged.filter(p => p.tobe === p.pick).length} / ${judged.length} 和我一致` : '等我听完'
    rows.push({ key: 'pick', group: '听', name: '同类里挑（动物叫声）', score })
  }
  if (listen.find) rows.push({ key: 'find', group: '听', name: '长录音里找', score: `${pct(listen.find.top1)} 第一个就对` })
  if (listen.realness)
    rows.push({ key: 'real', group: '听', name: '真录音还是合成', score: `真的 ${pct(listen.realness.real_ok)} 判真 · 它做的 ${pct(1 - listen.realness.made_ok)} 也判真` })
  rows.push({ key: 'speed', group: '速度', name: '常驻后每次', score: '做 0.05–0.3 秒 · 听 0.01–0.4 秒' })

  return (
    <Card>
      <CardHeader>
        <CardTitle>earshot 能做到什么</CardTitle>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className='w-12' />
              <TableHead>项目</TableHead>
              <TableHead>成绩</TableHead>
              <TableHead>评价</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map(row => (
              <TableRow key={row.key}>
                <TableCell className='text-muted-foreground'>{row.group}</TableCell>
                <TableCell>
                  <span className='flex items-center gap-1.5'>
                    {row.name}
                    <Tip>{soundVerdicts[row.key].how}</Tip>
                  </span>
                </TableCell>
                <TableCell className='font-medium tabular-nums'>{row.score}</TableCell>
                <TableCell>
                  <VerdictIcon verdict={soundVerdicts[row.key].verdict} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}

// 做音效：按组分 Tab，一张卡一个请求：播放、它挑的声音、自己听的判定、不认识的词；期望在问号里
export function SoundMake() {
  const { data, missing } = useSound()
  if (!data) return <DataState missing={missing} />
  const groups = groupBy(data.make, m => m.group_name)

  return (
    <Tabs defaultValue={groups[0][0]}>
      <TabsList variant='line'>
        {groups.map(([name, list]) => (
          <TabsTrigger key={name} value={name}>
            {name}
            <span className='text-muted-foreground'>{list.length}</span>
          </TabsTrigger>
        ))}
      </TabsList>
      {groups.map(([name, list]) => (
        <TabsContent key={name} value={name} className='grid gap-3 md:grid-cols-2 2xl:grid-cols-3'>
          {list.map(m => (
            <Card key={m.id} size='sm'>
              <CardContent className='flex items-center gap-3'>
                {m.file ? <PlayButton file={m.file} /> : null}
                <div className='grid min-w-0 flex-1 gap-1.5'>
                  <span className='flex items-center gap-1.5 truncate'>
                    {m.want}
                    <Tip>期望：{m.expect}</Tip>
                  </span>
                  <span className='flex flex-wrap gap-1'>
                    <Badge variant={m.on_topic ? 'secondary' : 'destructive'}>{m.sound ?? '没做出来'}</Badge>
                    {m.self_verdict ? (
                      <Tooltip>
                        <TooltipTrigger render={<Badge variant={yes(m.self_verdict) ? 'default' : 'outline'}>自己听：{verdictZh[m.self_verdict]}</Badge>} />
                        <TooltipContent>听着像：{m.heard_as?.join('、')}</TooltipContent>
                      </Tooltip>
                    ) : null}
                    {m.unknown?.map(word => (
                      <Badge key={word} variant='outline' className='line-through'>
                        {word}
                      </Badge>
                    ))}
                  </span>
                </div>
              </CardContent>
            </Card>
          ))}
        </TabsContent>
      ))}
    </Tabs>
  )
}

// 听声音：判断、挑选、找、真假、描述，各一个小 Tab
export function SoundListen() {
  const { data, missing } = useSound()
  if (!data) return <DataState missing={missing} />
  const { match, rank, find, realness, describe } = data.listen

  return (
    <Tabs defaultValue='match'>
      <TabsList variant='line'>
        {match ? <TabsTrigger value='match'>是不是 X</TabsTrigger> : null}
        {rank ? <TabsTrigger value='rank'>挑最像的</TabsTrigger> : null}
        {find ? <TabsTrigger value='find'>长录音里找</TabsTrigger> : null}
        {realness ? <TabsTrigger value='real'>真还是合成</TabsTrigger> : null}
        {describe ? <TabsTrigger value='describe'>这是什么</TabsTrigger> : null}
      </TabsList>

      {match ? (
        <TabsContent value='match'>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>录音</TableHead>
                <TableHead>对的</TableHead>
                <TableHead>易混的</TableHead>
                <TableHead>不相干</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {matchByCat(match.clips).map(({ cat, clips, wrong }) => (
                <TableRow key={cat}>
                  <TableCell>
                    <span className='flex items-center gap-1.5'>
                      {clips.map(clip => (
                        <PlayButton key={clip.file} file={clip.file} />
                      ))}
                      <span className='ml-1'>{escName[cat] ?? cat}</span>
                    </span>
                  </TableCell>
                  {(['right', 'near', 'far'] as const).map(kind => (
                    <TableCell key={kind}>
                      <Tooltip>
                        <TooltipTrigger
                          render={
                            <Badge variant={wrong[kind] ? 'destructive' : 'secondary'} className='tabular-nums'>
                              {wrong[kind] ? `错 ${wrong[kind]} / ${clips.length}` : '全对'}
                            </Badge>
                          }
                        />
                        <TooltipContent>{clips[0][kind].query}</TooltipContent>
                      </Tooltip>
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TabsContent>
      ) : null}

      {rank ? (
        <TabsContent value='rank' className='grid gap-3'>
          <p className='text-muted-foreground'>
            {rank.n - rank.misses.length} / {rank.n} 挑对，下面是挑错的
          </p>
          <div className='flex flex-wrap gap-2'>
            {rank.misses.map(miss => (
              <span key={miss.file} className='flex items-center gap-1.5'>
                <PlayButton file={miss.file} />
                {escName[miss.cat] ?? miss.cat}
                <Badge variant='destructive'>第 {(miss.pos ?? 9) + 1}</Badge>
              </span>
            ))}
          </div>
        </TabsContent>
      ) : null}

      {find ? (
        <TabsContent value='find'>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>60 秒录音</TableHead>
                <TableHead>找</TableHead>
                <TableHead>前 3 个结果</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {find.cases.map(c => (
                <TableRow key={c.file}>
                  <TableCell>
                    <span className='flex items-center gap-2'>
                      <PlayButton file={c.file} />
                      <span className='text-muted-foreground'>{escName[c.bed]}底噪</span>
                    </span>
                  </TableCell>
                  <TableCell>{escName[c.target]}</TableCell>
                  <TableCell>
                    <span className='flex flex-wrap gap-1'>
                      {c.hits.map((hit, i) => (
                        <Badge key={i} variant={hit.kind === 'target' ? 'default' : hit.kind === 'other' ? 'destructive' : 'outline'} className='tabular-nums'>
                          {Math.round(hit.start)}s {hit.kind === 'target' ? '✓' : escName[hit.cat]}
                        </Badge>
                      ))}
                    </span>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TabsContent>
      ) : null}

      {realness ? (
        <TabsContent value='real'>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>类别</TableHead>
                <TableHead>真录音 · {pct(realness.real_ok)} 判真</TableHead>
                <TableHead>earshot 做的 · {pct(1 - realness.made_ok)} 也判真</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {groupBy(realness.rows, r => r.cat).map(([cat, list]) => (
                <TableRow key={cat}>
                  <TableCell>{escName[cat] ?? cat}</TableCell>
                  {(['real', 'made'] as const).map(truth => (
                    <TableCell key={truth}>
                      <span className='flex flex-wrap gap-1.5'>
                        {list
                          .filter(r => r.truth === truth)
                          .map(r => (
                            <span key={r.file} className='flex items-center gap-1'>
                              <PlayButton file={r.file} />
                              <Badge variant={truth === 'made' ? 'outline' : r.p_real >= 0.5 ? 'secondary' : 'destructive'} className='tabular-nums'>
                                {r.p_real.toFixed(2)}
                              </Badge>
                            </span>
                          ))}
                      </span>
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TabsContent>
      ) : null}

      {describe ? (
        <TabsContent value='describe' className='grid gap-3 md:grid-cols-2 2xl:grid-cols-3'>
          {describe.map(d => (
            <Card key={d.file} size='sm'>
              <CardContent className='flex items-center gap-3'>
                <PlayButton file={d.file} />
                <div className='grid min-w-0 gap-1.5'>
                  <span className='flex items-center gap-1.5'>
                    {escName[d.cat] ?? d.cat}
                    <Tip>{d.summary}</Tip>
                  </span>
                  <span className='flex flex-wrap gap-1'>
                    {d.top.slice(0, 3).map(term => (
                      <Badge key={term} variant='secondary'>
                        {term}
                      </Badge>
                    ))}
                  </span>
                </div>
              </CardContent>
            </Card>
          ))}
        </TabsContent>
      ) : null}
    </Tabs>
  )
}

// AI 挑素材：每种动物一行，候选按 earshot 的排序，★ 是它挑的；tobe 选的标「我」；时长和听着像什么在悬停里
export function SoundPick() {
  const { data, missing } = useSound()
  if (!data) return <DataState missing={missing} />
  if (!data.pick.length) return <DataState missing />
  const judged = data.pick.filter(p => p.tobe)
  const same = judged.filter(p => p.tobe === p.pick).length

  return (
    <Card>
      <CardHeader>
        <CardTitle className='flex items-center gap-2'>
          低模城动物叫声
          <Tip>seek-asset 板 1m8svq 的 Freesound 候选，加一条 earshot 自己做的；按 earshot 的排序从左到右，★ 是它挑的</Tip>
          {judged.length ? (
            <Badge variant='secondary'>
              和我一致 {same} / {judged.length}
            </Badge>
          ) : null}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <Table>
          <TableBody>
            {data.pick.map(p => (
              <TableRow key={p.animal}>
                <TableCell className='w-20'>
                  <span className='flex items-center gap-1.5'>
                    {p.name}
                    <Tip>{p.say}</Tip>
                  </span>
                </TableCell>
                <TableCell>
                  <span className='flex flex-wrap items-center gap-2'>
                    {p.items.map(item => (
                      <Tooltip key={item.code}>
                        <TooltipTrigger
                          render={
                            <span className='flex items-center gap-1'>
                              <PlayButton file={item.file}>
                                {item.code === p.pick ? '★ ' : ''}
                                {item.code === 'made' ? 'AI 做' : item.code}
                              </PlayButton>
                              {p.tobe === item.code ? <Badge>我</Badge> : null}
                            </span>
                          }
                        />
                        <TooltipContent className='grid gap-0.5'>
                          <span>
                            {item.dur} 秒 · {verdictZh[item.verdict]} z {item.z}
                          </span>
                          <span>听着像：{item.like.join('、')}</span>
                          {item.code === 'made' ? <span>earshot 用的：{p.made.sound}</span> : null}
                        </TooltipContent>
                      </Tooltip>
                    ))}
                    {p.made.unknown.length ? (
                      <Badge variant='destructive' className='line-through'>
                        {p.made.unknown.join(' ')}
                      </Badge>
                    ) : null}
                  </span>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}

// 是不是 X 按类汇总：对的描述判「不是」、错的描述判「是」都算错；错得多的类排前面
function matchByCat(clips: NonNullable<Listen['match']>['clips']) {
  return groupBy(clips, clip => clip.cat)
    .map(([cat, list]) => {
      const wrong = {
        right: list.filter(clip => !yes(clip.right.verdict)).length,
        near: list.filter(clip => yes(clip.near.verdict)).length,
        far: list.filter(clip => yes(clip.far.verdict)).length,
      }
      return { cat, clips: list, wrong, total: wrong.right + wrong.near + wrong.far }
    })
    .sort((a, b) => b.total - a.total)
}
