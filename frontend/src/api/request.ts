import axios, { type AxiosInstance, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { apiBaseUrl, requestTimeout, tokenKey, tokenExpireKey } from '@/config'

// API 响应格式
export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T
}

// 创建 Axios 实例
const request: AxiosInstance = axios.create({
  baseURL: apiBaseUrl,
  timeout: requestTimeout,
  headers: {
    'Content-Type': 'application/json'
  }
})

function getValidToken(): string | null {
  const token = localStorage.getItem(tokenKey)
  const expiresAt = localStorage.getItem(tokenExpireKey)
  if (!token) return null
  if (expiresAt) {
    const expireTime = new Date(expiresAt).getTime()
    if (Number.isFinite(expireTime) && Date.now() >= expireTime) {
      localStorage.removeItem(tokenKey)
      localStorage.removeItem(tokenExpireKey)
      return null
    }
  }
  return token
}

// 请求拦截器
request.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    // 从 localStorage 获取 token 并添加到请求头
    const token = getValidToken()
    if (token && config.headers) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    console.error('请求错误：', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
request.interceptors.response.use(
  (response: AxiosResponse<ApiResponse>) => {
    const { data } = response
    // 业务错误处理
    if (data.code !== 0) {
      console.error('业务错误：', data.message)
      return Promise.reject(new Error(data.message || '请求失败'))
    }
    return response
  },
  (error) => {
    // HTTP 错误处理
    const status = error.response?.status
    const message = error.response?.data?.detail || error.response?.data?.message || error.message || '网络错误'

    // 401 未授权，清除Token并跳转登录页
    if (status === 401) {
      localStorage.removeItem(tokenKey)
      localStorage.removeItem(tokenExpireKey)
      // 避免在登录页重复跳转
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }

    console.error('响应错误：', message)
    return Promise.reject(error)
  }
)

export default request
