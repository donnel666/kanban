/**
 * API 相关的通用类型定义
 */

/**
 * API 错误响应接口
 */
export interface ApiError {
  response?: {
    data?: {
      detail?: {
        message?: string
        hint?: string
      } | string
    }
  }
}

/**
 * 从 API 错误中提取错误消息
 */
export function getErrorMessage(error: unknown, defaultMessage = '操作失败'): string {
  const err = error as ApiError
  const detail = err.response?.data?.detail

  if (typeof detail === 'string') {
    return detail
  }

  if (typeof detail === 'object' && detail.message) {
    return detail.message
  }

  return defaultMessage
}

/**
 * 从 API 错误中提取提示信息
 */
export function getErrorHint(error: unknown): string | undefined {
  const err = error as ApiError
  const detail = err.response?.data?.detail

  if (typeof detail === 'object' && detail.hint) {
    return detail.hint
  }

  return undefined
}
