import { useEffect, useSyncExternalStore } from 'react'
import { LoaderCircle, Pause, Play } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { fileUrl } from '@/lib/file'
import { cn } from '@/lib/utils'

// 全页只有一个播放器：点哪个按钮就换成哪段，上一段自然停掉，不会几段一起响
const player = typeof Audio === 'undefined' ? undefined : new Audio()
let snapshot = { src: '', state: 'idle' as 'idle' | 'loading' | 'playing' }
const listeners = new Set<() => void>()
const emit = (state: typeof snapshot.state) => {
  snapshot = { src: player?.getAttribute('src') ?? '', state }
  listeners.forEach(listener => listener())
}
if (player) {
  player.addEventListener('playing', () => emit('playing'))
  // 换下一段时旧的那段也会发 pause，这时已经在放新的了，不算停
  player.addEventListener('pause', () => player.paused && emit('idle'))
  player.addEventListener('ended', () => emit('idle'))
  player.addEventListener('error', () => emit('idle'))
  // 页面上还留着的原生播放器（时间轴、视频）开始播时，也把按钮这边停掉；反过来按钮开播时停掉它们
  document.addEventListener('play', event => event.target !== player && player.pause(), true)
}

function toggle(src: string) {
  if (!player) return
  if (snapshot.src === src && snapshot.state !== 'idle') return player.pause()
  start(src)
}

function start(src: string, at?: number) {
  if (!player) return
  document.querySelectorAll('audio, video').forEach(media => (media as HTMLMediaElement).pause())
  if (player.getAttribute('src') !== src) player.src = src
  if (at != null) player.currentTime = at
  if (!player.paused) return
  emit('loading')
  player.play().catch(() => emit('idle'))
}

// 从某一秒开始放（长音频时间轴点一段用）
export function playAt(file: string, at: number) {
  start(fileUrl(file), at)
}

// 播放位置单独订阅，只有要画进度的地方用，不让每个按钮跟着刷新
const timeListeners = new Set<() => void>()
player?.addEventListener('timeupdate', () => timeListeners.forEach(listener => listener()))
export function usePlayTime(file: string) {
  const src = fileUrl(file)
  return useSyncExternalStore(
    listener => {
      timeListeners.add(listener)
      return () => timeListeners.delete(listener)
    },
    () => (player && player.getAttribute('src') === src ? player.currentTime : 0)
  )
}

const subscribe = (listener: () => void) => {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

// 播放按钮：只有播放 / 暂停，不显示进度；children 是按钮上的字，不给就是一个圆的图标按钮
export function PlayButton(props: { file: string; children?: React.ReactNode; autoPlay?: boolean; className?: string }) {
  const src = fileUrl(props.file)
  const current = useSyncExternalStore(subscribe, () => snapshot)
  const state = current.src === src ? current.state : 'idle'
  const Icon = state === 'loading' ? LoaderCircle : state === 'playing' ? Pause : Play

  useEffect(() => {
    if (props.autoPlay) toggle(src)
    // 只在第一次出现时自动播
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <Button
      variant={state === 'idle' ? 'outline' : 'default'}
      size={props.children ? 'sm' : 'icon-sm'}
      className={cn('tabular-nums', props.className)}
      onClick={event => {
        event.stopPropagation()
        toggle(src)
      }}
    >
      <Icon className={cn(state === 'loading' && 'animate-spin')} />
      {props.children}
    </Button>
  )
}
