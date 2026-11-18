import { FileQuestion } from 'lucide-react'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Skeleton } from '@/components/ui/skeleton'

// 数据还在读或者没导出时的占位
export function DataState(props: { missing?: boolean }) {
  if (!props.missing) return <Skeleton className='h-96 w-full' />
  return (
    <Empty>
      <EmptyHeader>
        <EmptyMedia variant='icon'>
          <FileQuestion />
        </EmptyMedia>
        <EmptyTitle>还没有数据</EmptyTitle>
        <EmptyDescription>在工程根目录运行 pnpm showcase:export 导出</EmptyDescription>
      </EmptyHeader>
    </Empty>
  )
}
