import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

// className 合并
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

// 按键分组，保持第一次出现的顺序（tsconfig 的 lib 没到 es2024，用不了 Object.groupBy）
export function groupBy<T>(items: T[], key: (item: T) => string) {
  const groups = new Map<string, T[]>()
  for (const item of items) groups.set(key(item), [...(groups.get(key(item)) ?? []), item])
  return [...groups]
}
