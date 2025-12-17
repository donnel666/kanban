import type { TrashType } from '@/api/trash'

/**
 * 回收站项目类型标签映射
 */
export const TRASH_TYPE_LABELS: Record<TrashType, string> = {
  board: '看板',
  list: '泳道',
  task: '任务',
} as const

/**
 * 回收站项目类型标签颜色映射
 */
export const TRASH_TYPE_COLORS: Record<TrashType, 'info' | 'success' | 'warning'> = {
  board: 'info',
  list: 'success',
  task: 'warning',
} as const
