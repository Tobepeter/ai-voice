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
  { id: 'overview', label: '总览', icon: LayoutDashboard, claim: '全在本机跑，每件事用哪个看这张表', page: OverviewPage },
  { id: 'stt', label: '语音识别', icon: AudioLines, claim: '现在用 Qwen3-ASR 0.6B，建议换 1.7B：中文更准，其他不变', page: SttPage },
  { id: 'media', label: '视频转写', icon: Clapperboard, claim: '视频也用本机 Qwen：不漏句、不编字幕', page: MediaPage },
  { id: 'vad', label: '长音频切段', icon: Scissors, claim: '换 onnx 版以后，不会越往后切得越碎', page: VadPage },
  { id: 'tidy', label: '口语整理', icon: MessageSquareText, claim: '继续用 4B + LoRA，五个新模型都没超过它', page: TidyPage },
  { id: 'tts', label: '语音合成', icon: Speech, claim: '日常用 Qwen3-TTS 1.7B，参考录音有底噪就换 VoxCPM2', page: TtsPage },
  { id: 'sound', label: '音效', icon: Ear, claim: '用英文描述就能做音效；中文不行，易混的声音也分不清', page: SoundPage },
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
