import request, { type ApiResponse } from './request'
import type { UserInfoData } from './auth'

// 任务优先级枚举
export type TaskPriority = 'none' | 'low' | 'medium' | 'high'

// 任务信息
export interface Task {
  id: number
  title: string
  description: string | null
  list_id: number
  board_id: number
  position: number
  priority: TaskPriority
  due_date: string | null
  original_due_date: string | null
  assignee_id: number | null
  creator_id: number
  completed: boolean
  completed_at: string | null
  created_at: string
  updated_at: string
}

// 子任务信息
export interface TaskItem {
  id: number
  title: string
  completed: boolean
  completed_at: string | null
  position: number
  task_id: number
  creator_id: number | null
  created_at: string
}

// 任务日志类型
export type TaskLogType =
  | 'task_created'
  | 'task_completed'
  | 'task_reopened'
  | 'item_added'
  | 'item_completed'
  | 'item_uncompleted'
  | 'assignee_changed'
  | 'due_date_changed'
  | 'due_date_postponed'
  | 'priority_changed'
  | 'list_changed'
  | 'participant_added'
  | 'participant_removed'

// 任务日志信息
export interface TaskLog {
  id: number
  task_id: number
  log_type: TaskLogType
  content: string
  duration_days: number | null
  user_id: number | null
  user: UserInfoData | null
  created_at: string
}

// 任务信息（含关联）
export interface TaskWithRelations extends Task {
  assignee: UserInfoData | null
  creator: UserInfoData
  items: TaskItem[]
  participants: UserInfoData[]
  logs: TaskLog[]
}

// 创建任务参数
export interface CreateTaskParams {
  title: string
  description?: string
  list_id: number
  priority?: TaskPriority
  due_date?: string
  assignee_id?: number
  participant_ids?: number[]
}

// 更新任务参数
export interface UpdateTaskParams {
  title?: string
  description?: string
  list_id?: number
  priority?: TaskPriority
  due_date?: string
  assignee_id?: number | null
  participant_ids?: number[]
}

// 任务排序项
export interface ReorderTaskItem {
  id: number
  list_id: number
  position: number
}

// 批量排序参数
export interface ReorderTasksParams {
  items: ReorderTaskItem[]
}

// 评论信息
export interface Comment {
  id: number
  content: string
  task_id: number
  user_id: number
  created_at: string
  updated_at: string
}

// 评论信息（含用户和附件）
export interface CommentWithUser extends Comment {
  user: UserInfoData
  attachments: Attachment[]
}

// 创建评论参数
export interface CreateCommentParams {
  content: string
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

// ==================== 任务 CRUD ====================

// 创建任务
export function createTask(boardId: number, params: CreateTaskParams) {
  return request.post<ApiResponse<TaskWithRelations>>(`/boards/${boardId}/tasks`, params)
}

// 获取任务列表
export function getTasks(boardId: number) {
  return request.get<ApiResponse<TaskWithRelations[]>>(`/boards/${boardId}/tasks`)
}

// 获取任务详情
export function getTask(boardId: number, taskId: number) {
  return request.get<ApiResponse<TaskWithRelations>>(`/boards/${boardId}/tasks/${taskId}`)
}

// 更新任务
export function updateTask(boardId: number, taskId: number, params: UpdateTaskParams) {
  return request.put<ApiResponse<TaskWithRelations>>(`/boards/${boardId}/tasks/${taskId}`, params)
}

// 删除任务
export function deleteTask(boardId: number, taskId: number) {
  return request.delete<ApiResponse<null>>(`/boards/${boardId}/tasks/${taskId}`)
}

// 批量更新任务排序
export function reorderTasks(boardId: number, params: ReorderTasksParams) {
  return request.put<ApiResponse<TaskWithRelations[]>>(`/boards/${boardId}/tasks/reorder`, params)
}

// ==================== 评论 CRUD ====================

// 添加评论
export function createComment(taskId: number, params: CreateCommentParams) {
  return request.post<ApiResponse<CommentWithUser>>(`/tasks/${taskId}/comments`, params)
}

// 获取评论列表
export function getComments(taskId: number) {
  return request.get<ApiResponse<CommentWithUser[]>>(`/tasks/${taskId}/comments`)
}

// 更新评论
export function updateComment(taskId: number, commentId: number, params: CreateCommentParams) {
  return request.put<ApiResponse<CommentWithUser>>(`/tasks/${taskId}/comments/${commentId}`, params)
}

// 删除评论
export function deleteComment(taskId: number, commentId: number) {
  return request.delete<ApiResponse<null>>(`/tasks/${taskId}/comments/${commentId}`)
}

// ==================== 子任务 CRUD ====================

// 创建子任务参数
export interface CreateTaskItemParams {
  title: string
}

// 更新子任务参数
export interface UpdateTaskItemParams {
  title?: string
  completed?: boolean
}

// 创建子任务
export function createTaskItem(taskId: number, params: CreateTaskItemParams) {
  return request.post<ApiResponse<TaskItem>>(`/tasks/${taskId}/items`, params)
}

// 更新子任务
export function updateTaskItem(taskId: number, itemId: number, params: UpdateTaskItemParams) {
  return request.put<ApiResponse<TaskItem>>(`/tasks/${taskId}/items/${itemId}`, params)
}

// 删除子任务
export function deleteTaskItem(taskId: number, itemId: number) {
  return request.delete<ApiResponse<null>>(`/tasks/${taskId}/items/${itemId}`)
}

// 批量更新子任务完成状态
export function batchUpdateTaskItems(taskId: number, completed: boolean) {
  return request.put<ApiResponse<TaskItem[]>>(`/tasks/${taskId}/items/batch?completed=${completed}`)
}

// 子任务排序项
export interface ReorderTaskItemItem {
  id: number
  position: number
}

// 批量排序子任务参数
export interface ReorderTaskItemsParams {
  items: ReorderTaskItemItem[]
}

// 批量更新子任务排序
export function reorderTaskItems(taskId: number, params: ReorderTaskItemsParams) {
  return request.put<ApiResponse<TaskItem[]>>(`/tasks/${taskId}/items/reorder`, params)
}

// ==================== 任务图片 ====================

// 图片信息
export interface TaskImage {
  id: number
  task_id: number
  filename: string
  content_type: string
  size: number
  created_at: string
  url?: string  // 签名访问 URL
  expires_at?: number  // URL过期时间戳（秒）
}

// 上传任务图片
export function uploadTaskImage(taskId: number, file: File) {
  const formData = new FormData()
  formData.append('file', file)
  return request.post<ApiResponse<TaskImage>>(`/tasks/${taskId}/images`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  })
}

// 获取任务图片签名URL
export function getTaskImageSignedUrl(imageId: number) {
  return request.get<ApiResponse<{ url: string; expires_at: number }>>(`/task-images/${imageId}/sign`)
}

// 批量签名响应类型
export interface BatchSignResponse {
  success: Array<{ id: number; url: string; expires_at: number }>
  failed: Array<{ id: number; reason: string }>
}

// 批量获取任务图片签名URL
export function batchGetTaskImageSignedUrls(ids: number[]) {
  return request.post<ApiResponse<BatchSignResponse>>(`/task-images/batch-sign`, ids)
}

// 删除任务图片
export function deleteTaskImage(imageId: number) {
  return request.delete<ApiResponse<null>>(`/task-images/${imageId}`)
}

// ==================== 评论附件 ====================

// 附件信息
export interface Attachment {
  id: number
  comment_id: number
  filename: string
  content_type: string
  size: number
  created_at: string
  url?: string  // 签名访问 URL
  expires_at?: number  // URL过期时间戳（秒）
}

// 上传评论附件
export function uploadCommentAttachment(commentId: number, file: File) {
  const formData = new FormData()
  formData.append('file', file)
  return request.post<ApiResponse<Attachment>>(`/comments/${commentId}/attachments`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  })
}

// 获取附件签名URL（用于下载）
export function getAttachmentSignedUrl(attachmentId: number) {
  return request.get<ApiResponse<{ url: string; expires_at: number }>>(`/attachments/${attachmentId}/sign`)
}

// 批量获取附件签名URL
export function batchGetAttachmentSignedUrls(ids: number[]) {
  return request.post<ApiResponse<BatchSignResponse>>(`/attachments/batch-sign`, ids)
}

// 批量上传评论附件
export function batchUploadCommentAttachments(commentId: number, files: File[]) {
  const formData = new FormData()
  files.forEach(file => formData.append('files', file))
  return request.post<ApiResponse<Attachment[]>>(`/comments/${commentId}/attachments/batch`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  })
}

// 删除附件
export function deleteAttachment(attachmentId: number) {
  return request.delete<ApiResponse<null>>(`/attachments/${attachmentId}`)
}
