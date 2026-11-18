import { useEffect, useState } from 'react'
import { fileUrl } from '@/lib/file'

// 看板数据由 scripts/showcase/export.py 导出到 data/outputs/showcase/，不进 Git；没导出时返回 missing
export function useShowcase<T>(name: string) {
  const [state, setState] = useState<{ data?: T; missing?: boolean }>({})

  useEffect(() => {
    let alive = true
    // 重新导出后刷新就能看到，不走浏览器缓存
    fetch(fileUrl(`data/outputs/showcase/${name}.json`), { cache: 'no-store' })
      .then(response => (response.ok ? response.json() : Promise.reject(response.status)))
      .then(data => alive && setState({ data }))
      .catch(() => alive && setState({ missing: true }))
    return () => {
      alive = false
    }
  }, [name])
  return state
}
