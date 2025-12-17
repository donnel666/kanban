import request, { type ApiResponse } from './request'

// 用户角色
export type UserRole = 'system_admin' | 'admin' | 'member'

// 用户信息
export interface User {
  id: number
  username: string
  display_name: string
  role: UserRole
  is_active: boolean
  avatar_url: string | null
  created_at: string
  updated_at: string
}

// 分页元数据
export interface PaginationMeta {
  page: number
  page_size: number
  total: number
  total_pages: number
}

// 用户列表响应
export interface UserListResponse {
  items: User[]
  meta: PaginationMeta
}

// 创建用户参数
export interface CreateUserParams {
  username: string
  password: string
  display_name: string
  role?: UserRole
}

// 更新用户参数
export interface UpdateUserParams {
  username?: string
  display_name?: string
  role?: UserRole
}

// 更新用户状态参数
export interface UpdateUserStatusParams {
  is_active: boolean
}

// 重置密码参数
export interface ResetPasswordParams {
  password: string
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

// ==================== 用户管理 API（仅管理员） ====================

// 获取用户列表
export function getUsers(page = 1, pageSize = 20, q = '') {
  return request.get<ApiResponse<UserListResponse>>('/users', {
    params: { page, page_size: pageSize, q }
  })
}

// 创建用户
export function createUser(params: CreateUserParams) {
  return request.post<ApiResponse<User>>('/users', params)
}

// 获取用户详情
export function getUser(userId: number) {
  return request.get<ApiResponse<User>>(`/users/${userId}`)
}

// 更新用户信息
export function updateUser(userId: number, params: UpdateUserParams) {
  return request.put<ApiResponse<User>>(`/users/${userId}`, params)
}

// 更新用户状态（禁用/启用）
export function updateUserStatus(userId: number, params: UpdateUserStatusParams) {
  return request.put<ApiResponse<User>>(`/users/${userId}/status`, params)
}

// 重置用户密码
export function resetUserPassword(userId: number, params: ResetPasswordParams) {
  return request.put<ApiResponse<null>>(`/users/${userId}/password`, params)
}

// 检查用户名是否可用
export function checkUsername(username: string, excludeId?: number) {
  const url = `/users/check-username/${encodeURIComponent(username)}${excludeId ? `?exclude_id=${excludeId}` : ''}`
  return request.get<ApiResponse<{ available: boolean }>>(url)
}
