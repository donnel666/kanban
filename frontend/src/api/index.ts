import request, { type ApiResponse } from './request'

// 健康检查接口
export interface HealthData {
  status: string
  service: string
}

// 健康检查
export function getHealth() {
  return request.get<ApiResponse<HealthData>>('/health')
}
