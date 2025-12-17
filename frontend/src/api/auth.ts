import request, { type ApiResponse } from './request'

// 登录请求参数
export interface LoginParams {
  username: string
  password: string
  remember_me?: boolean
}

// Token响应数据
export interface TokenData {
  access_token: string
  token_type: string
  expires_at: string
}

// 用户信息响应
export interface UserInfoData {
  id: number
  username: string
  display_name: string
  role: 'system_admin' | 'admin' | 'member'
  is_active: boolean
  avatar_url: string | null
  created_at: string
  updated_at: string
}

// 权限数据响应
export interface OwnedResources {
  teams: number[]
  boards: number[]
  tasks: number[]
  subtasks?: number[]
}

export interface UserPermissions {
  globalRole: string
  teamRoles: Record<string, string>
  ownedResources: OwnedResources
}

// 登录
export function login(params: LoginParams) {
  return request.post<ApiResponse<TokenData>>('/auth/login', params)
}

// 获取当前用户信息
export function getCurrentUser() {
  return request.get<ApiResponse<UserInfoData>>('/auth/me')
}

// 获取当前用户权限数据
export function getPermissions() {
  return request.get<ApiResponse<UserPermissions>>('/auth/permissions')
}
