import { useEffect, useState } from 'react'
import { AudioLines, AudioWaveform, Clapperboard, Ear, LayoutDashboard, Lightbulb, MessageSquareText, Scissors, Speech } from 'lucide-react'
import { ThemeToggle } from '@/components/theme-toggle'
import { Alert, AlertTitle } from '@/components/ui/alert'
import { Breadcrumb, BreadcrumbItem, BreadcrumbList, BreadcrumbPage, BreadcrumbSeparator } from '@/components/ui/breadcrumb'
import { Separator } from '@/components/ui/separator'
import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
} from '@/components/ui/sidebar'
import { MediaPage } from '@/pages/media'
import { OverviewPage } from '@/pages/overview'
import { SoundPage } from '@/pages/sound'
import { SttPage } from '@/pages/stt'
import { TidyPage } from '@/pages/tidy'
import { TtsPage } from '@/pages/tts'
import { VadPage } from '@/pages/vad'

// 先看总览的结论，再进各页；每页只说一件事，claim 就是那件事，页内先「结论」后明细
const pages = [
  { id: 'overview', label: '总览', icon: LayoutDashboard, claim: '全在本机跑：识别用 Qwen3-ASR，整理用 Qwen3.5 4B + LoRA，合成用 Qwen3-TTS 1.7B', page: OverviewPage },
  { id: 'stt', label: '语音识别', icon: AudioLines, claim: '日常用 Qwen3-ASR：中英夹杂最准、静音不编字，比 Nano 快 5 倍', page: SttPage },
  { id: 'media', label: '视频转写', icon: Clapperboard, claim: '视频也用本机 Qwen：不漏句、不编字幕，约 50 倍速', page: MediaPage },
  { id: 'vad', label: '长音频切段', icon: Scissors, claim: '换 onnx 版 VAD，7 分钟音频从 71 段降到 22 段，不再越说越碎', page: VadPage },
  { id: 'tidy', label: '口语整理', icon: MessageSquareText, claim: '4B + LoRA 收拾改口、列举、口头禅，不改意思；固定格式交给规则层', page: TidyPage },
  { id: 'tts', label: '语音合成', icon: Speech, claim: '日常用 Qwen3-TTS 1.7B：读得最准、比实时快 4 倍；参考录音有底噪时 VoxCPM2 更像；IndexTTS 2.5 长句常没声音；都还没人工听', page: TtsPage },
  { id: 'sound', label: '音效', icon: Ear, claim: 'earshot：英文描述做音效大多对题、只要零点几秒；听得出是什么，但分不清易混的、也不管一声还是几声；中文和库里没有的不会说不行', page: SoundPage },
]

// 视觉看板：shadcn 默认 Sidebar，右侧一页一个结论
export function App() {
  const [currId, setCurrId] = useHashPage()
  const curr = pages.find(page => page.id === currId) ?? pages[0]
  const Page = curr.page

  return (
    <SidebarProvider>
      <Sidebar collapsible='icon'>
        <SidebarHeader>
          <SidebarMenu>
            <SidebarMenuItem>
              {/* 照官方 sidebar-07 的头部：方块图标 + 两行文字 */}
              <SidebarMenuButton size='lg'>
                <div className='flex aspect-square size-8 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground'>
                  <AudioWaveform className='size-4' />
                </div>
                <div className='grid flex-1 text-left text-sm leading-tight'>
                  <span className='truncate font-medium'>AI 语音</span>
                  <span className='truncate text-xs'>实验看板</span>
                </div>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarHeader>
        <SidebarContent>
          <SidebarGroup>
            <SidebarGroupContent>
              <SidebarMenu>
                {pages.map(page => (
                  <SidebarMenuItem key={page.id}>
                    <SidebarMenuButton isActive={page.id === curr.id} tooltip={page.label} onClick={() => setCurrId(page.id)}>
                      <page.icon />
                      <span>{page.label}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        </SidebarContent>
        <SidebarRail />
      </Sidebar>

      <SidebarInset>
        {/* 顶栏：照官方 sidebar-07，折叠按钮 + 短分隔线 + 面包屑 */}
        <header className='flex h-16 shrink-0 items-center gap-2 transition-[width,height] ease-linear group-has-data-[collapsible=icon]/sidebar-wrapper:h-12'>
          <div className='flex items-center gap-2 px-4'>
            <SidebarTrigger className='-ml-1' />
            <Separator orientation='vertical' className='mr-2 data-[orientation=vertical]:h-4' />
            <Breadcrumb>
              <BreadcrumbList>
                <BreadcrumbItem className='hidden md:block'>AI 语音</BreadcrumbItem>
                <BreadcrumbSeparator className='hidden md:block' />
                <BreadcrumbItem>
                  <BreadcrumbPage>{curr.label}</BreadcrumbPage>
                </BreadcrumbItem>
              </BreadcrumbList>
            </Breadcrumb>
          </div>
          <div className='ml-auto px-4'>
            <ThemeToggle />
          </div>
        </header>
        <div className='flex flex-1 flex-col gap-4 p-4 pt-0'>
          {/* 本页结论 */}
          <Alert>
            <Lightbulb />
            <AlertTitle>{curr.claim}</AlertTitle>
          </Alert>
          <Page />
        </div>
      </SidebarInset>
    </SidebarProvider>
  )
}

// 当前页记在地址 hash 里，刷新和前进后退都保留
function useHashPage() {
  const read = () => location.hash.slice(1)
  const [id, setId] = useState(read)

  useEffect(() => {
    const onChange = () => setId(read())
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])

  const go = (next: string) => {
    location.hash = next
  }
  return [id, go] as const
}
