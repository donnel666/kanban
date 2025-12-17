import request, { type ApiResponse } from './request'
import type { TokenData } from './auth'

// 系统状态响应
export interface SystemStatusData {
  activated: boolean
}

// 系统激活请求参数
export interface ActivateParams {
  username: string
  password: string
  display_name: string
}

// 获取系统状态
export function getSystemStatus() {
  return request.get<ApiResponse<SystemStatusData>>('/system/status')
}

// 激活系统
export function activateSystem(params: ActivateParams) {
  return request.post<ApiResponse<TokenData>>('/system/activate', params)
}

// 日志模块
export type LogModule = 'system' | 'user' | 'team' | 'board' | 'task'

// 日志动作
export type LogAction = 'login' | 'logout' | 'create' | 'update' | 'delete' | 'enable' | 'disable' | 'reset_password' | 'add_member' | 'remove_member' | 'change_role'

// 日志状态
export type LogStatus = 'success' | 'failure'

// 系统日志
export interface SystemLog {
  id: number
  module: LogModule
  action: LogAction
  status: LogStatus
  description: string
  operator_id?: number
  operator_name?: string
  target_type?: string
  target_id?: number
  target_name?: string
  created_at: string
}

// 系统日志列表响应
export interface SystemLogListData {
  items: SystemLog[]
  total: number
}

// 获取系统日志
export function getSystemLogs(params?: {
  module?: LogModule
  action?: LogAction
  operator_id?: number
  start_time?: string
  end_time?: string
  limit?: number
  offset?: number
}) {
  return request.get<ApiResponse<SystemLogListData>>('/system/logs', { params })
}
