import request, { type ApiResponse } from './request'
import type { UserInfoData } from './auth'

// 更新个人资料
export function updateProfile(params: { username?: string; display_name?: string }) {
  return request.put<ApiResponse<UserInfoData>>('/profile', params)
}

// 检查用户名是否可用
export function checkUsername(username: string) {
  return request.get<ApiResponse<{ available: boolean }>>(`/profile/check-username/${encodeURIComponent(username)}`)
}

// 修改密码
export function changePassword(params: { old_password: string; new_password: string }) {
  return request.put<ApiResponse<null>>('/profile/password', params)
}

// 上传头像
export function uploadAvatar(file: File) {
  const formData = new FormData()
  formData.append('file', file)
  return request.post<ApiResponse<{ avatar_url: string }>>('/profile/avatar', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}

// 验证密码
export function verifyPassword(password: string) {
  return request.post<ApiResponse<{ valid: boolean }>>('/profile/verify-password', { password })
}
