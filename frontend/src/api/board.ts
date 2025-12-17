import request, { type ApiResponse } from './request'
import type { UserInfoData } from './auth'

// 看板信息
export interface Board {
  id: number
  name: string
  description: string | null
  team_id: number
  creator_id: number
  created_at: string
  updated_at: string
}

// 看板信息（含创建者）
export interface BoardWithCreator extends Board {
  creator: UserInfoData
}

// 列表信息
export interface BoardList {
  id: number
  name: string
  board_id: number
  position: number
  created_at: string
  updated_at: string
}

// 创建看板参数
export interface CreateBoardParams {
  name: string
  description?: string
  team_id: number
}

// 更新看板参数
export interface UpdateBoardParams {
  name?: string
  description?: string
}

// 创建列表参数
export interface CreateListParams {
  name: string
}

// 更新列表参数
export interface UpdateListParams {
  name?: string
}

// 列表排序项
export interface ReorderListItem {
  id: number
  position: number
}

// 批量排序参数
export interface ReorderListsParams {
  items: ReorderListItem[]
}

// API 错误响应类型
export interface ApiErrorResponse {
  response?: {
    status?: number
    data?: {
      detail?: string
      message?: string
    }
  }
}

// 提取错误消息
export function getErrorMessage(error: unknown, defaultMsg: string): string {
  const err = error as ApiErrorResponse
  return err.response?.data?.detail || err.response?.data?.message || defaultMsg
}

// ==================== 看板 CRUD ====================

// 创建看板
export function createBoard(params: CreateBoardParams) {
  return request.post<ApiResponse<BoardWithCreator>>('/boards', params)
}

// 获取看板列表（可选按团队筛选）
export function getBoards(teamId?: number) {
  return request.get<ApiResponse<BoardWithCreator[]>>('/boards', {
    params: teamId ? { team_id: teamId } : undefined
  })
}

// 获取看板详情
export function getBoard(boardId: number) {
  return request.get<ApiResponse<BoardWithCreator>>(`/boards/${boardId}`)
}

// 更新看板信息
export function updateBoard(boardId: number, params: UpdateBoardParams) {
  return request.put<ApiResponse<Board>>(`/boards/${boardId}`, params)
}

// 删除看板
export function deleteBoard(boardId: number) {
  return request.delete<ApiResponse<null>>(`/boards/${boardId}`)
}

// ==================== 列表管理 ====================

// 创建列表
export function createBoardList(boardId: number, params: CreateListParams) {
  return request.post<ApiResponse<BoardList>>(`/boards/${boardId}/lists`, params)
}

// 获取看板的所有列表
export function getBoardLists(boardId: number) {
  return request.get<ApiResponse<BoardList[]>>(`/boards/${boardId}/lists`)
}

// 更新列表
export function updateBoardList(boardId: number, listId: number, params: UpdateListParams) {
  return request.put<ApiResponse<BoardList>>(`/boards/${boardId}/lists/${listId}`, params)
}

// 删除列表
export function deleteBoardList(boardId: number, listId: number) {
  return request.delete<ApiResponse<null>>(`/boards/${boardId}/lists/${listId}`)
}

// 批量更新列表排序
export function reorderBoardLists(boardId: number, params: ReorderListsParams) {
  return request.put<ApiResponse<BoardList[]>>(`/boards/${boardId}/lists/reorder`, params)
}
