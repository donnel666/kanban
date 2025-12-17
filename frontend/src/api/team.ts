import request, { type ApiResponse } from './request'
import type { UserInfoData } from './auth'

// 团队角色
export type TeamRole = 'admin' | 'member'

// 团队信息
export interface Team {
  id: number
  name: string
  description: string | null
  creator_id: number
  created_at: string
  updated_at: string
}

// 团队信息（含创建者）
export interface TeamWithCreator extends Team {
  creator: UserInfoData
}

// 团队成员信息
export interface TeamMember {
  id: number
  team_id: number
  user_id: number
  role: TeamRole
  joined_at: string
  user: UserInfoData
}

// 创建团队参数
export interface CreateTeamParams {
  name: string
  description?: string
}

// 更新团队参数
export interface UpdateTeamParams {
  name?: string
  description?: string
}

// 添加成员参数（只能添加为普通成员）
export interface AddMemberParams {
  user_id: number
}

// 批量添加成员参数
export interface BatchAddMembersParams {
  user_ids: number[]
}

// 批量添加失败项
export interface FailedMemberItem {
  user_id: number
  reason: string
}

// 批量添加结果
export interface BatchAddResult {
  success: number[]
  failed: FailedMemberItem[]
}

// 更新成员角色参数
export interface UpdateMemberRoleParams {
  role: TeamRole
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

// ==================== 团队 CRUD ====================

// 创建团队
export function createTeam(params: CreateTeamParams) {
  return request.post<ApiResponse<TeamWithCreator>>('/teams', params)
}

// 获取我的团队列表
export function getMyTeams() {
  return request.get<ApiResponse<TeamWithCreator[]>>('/teams')
}

// 获取团队详情
export function getTeam(teamId: number) {
  return request.get<ApiResponse<TeamWithCreator>>(`/teams/${teamId}`)
}

// 更新团队信息
export function updateTeam(teamId: number, params: UpdateTeamParams) {
  return request.put<ApiResponse<Team>>(`/teams/${teamId}`, params)
}

// 删除团队
export function deleteTeam(teamId: number) {
  return request.delete<ApiResponse<null>>(`/teams/${teamId}`)
}

// ==================== 成员管理 ====================

// 获取团队成员列表
export function getTeamMembers(teamId: number) {
  return request.get<ApiResponse<TeamMember[]>>(`/teams/${teamId}/members`)
}

// 添加团队成员
export function addTeamMember(teamId: number, params: AddMemberParams) {
  return request.post<ApiResponse<TeamMember>>(`/teams/${teamId}/members`, params)
}

// 批量添加成员
export function batchAddMembers(teamId: number, params: BatchAddMembersParams) {
  return request.post<ApiResponse<BatchAddResult>>(`/teams/${teamId}/members/batch`, params)
}

// 更新成员角色
export function updateMemberRole(teamId: number, userId: number, params: UpdateMemberRoleParams) {
  return request.put<ApiResponse<TeamMember>>(`/teams/${teamId}/members/${userId}`, params)
}

// 移除成员
export function removeMember(teamId: number, userId: number) {
  return request.delete<ApiResponse<null>>(`/teams/${teamId}/members/${userId}`)
}

// 离开团队
export function leaveTeam(teamId: number) {
  return request.post<ApiResponse<null>>(`/teams/${teamId}/leave`)
}

// ==================== 用户搜索 ====================

// 搜索用户（返回简单数组）
export function searchUsers(keyword: string, limit?: number) {
  return request.get<ApiResponse<UserInfoData[]>>('/users/search', {
    params: { q: keyword, limit }
  })
}

// 获取所有活跃用户（用于一键全选）
export function getAllActiveUsers() {
  return request.get<ApiResponse<UserInfoData[]>>('/users/all')
}
