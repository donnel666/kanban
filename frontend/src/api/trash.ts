import request, { type ApiResponse } from './request'

export type TrashType = 'board' | 'list' | 'task'

export interface TrashItem {
  id: number
  item_type: TrashType
  item_id: number
  item_data: Record<string, unknown>
  team_id: number
  board_id: number | null
  deleted_by_id: number
  deleted_by_name: string
  deleted_at: string
}

// 获取所有团队的回收站列表
export function getAllTrashItems(itemType?: TrashType) {
  return request.get<ApiResponse<TrashItem[]>>('/trash', {
    params: itemType ? { item_type: itemType } : undefined
  })
}

// 获取指定团队的回收站列表
export function getTrashItems(teamId: number, itemType?: TrashType) {
  return request.get<ApiResponse<TrashItem[]>>(`/teams/${teamId}/trash`, {
    params: itemType ? { item_type: itemType } : undefined
  })
}

// 恢复回收站项目
export function restoreTrashItem(teamId: number, itemId: number) {
  return request.post<ApiResponse<null>>(`/teams/${teamId}/trash/${itemId}/restore`)
}

// 永久删除回收站项目
export function deleteTrashItem(teamId: number, itemId: number) {
  return request.delete<ApiResponse<null>>(`/teams/${teamId}/trash/${itemId}`)
}

// 清空回收站
export function emptyTrash(teamId: number) {
  return request.delete<ApiResponse<null>>(`/teams/${teamId}/trash`)
}
