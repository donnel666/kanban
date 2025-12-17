/**
 * 统一错误处理组合式函数
 */

import { ref } from 'vue'

/**
 * 错误类型
 */
export type ErrorType = 'network' | 'auth' | 'validation' | 'business' | 'unknown'

/**
 * 结构化错误信息
 */
export interface AppError {
  /** 错误类型 */
  type: ErrorType
  /** 错误消息 */
  message: string
  /** 原始错误 */
  originalError?: Error
  /** HTTP状态码 */
  statusCode?: number
  /** 错误代码 */
  code?: string
}

/**
 * 从异常中提取错误信息
 */
export function parseError(error: unknown): AppError {
  // 已经是 AppError
  if (isAppError(error)) {
    return error
  }

  // Axios 错误
  if (isAxiosError(error)) {
    const status = error.response?.status
    const message = error.response?.data?.detail
      || error.response?.data?.message
      || error.message
      || '网络请求失败'

    // 根据状态码确定错误类型
    let type: ErrorType = 'network'
    if (status === 401) {
      type = 'auth'
    } else if (status === 400 || status === 422) {
      type = 'validation'
    } else if (status && status >= 400 && status < 500) {
      type = 'business'
    }

    return {
      type,
      message,
      statusCode: status,
      originalError: error instanceof Error ? error : new Error(message),
    }
  }

  // 普通 Error
  if (error instanceof Error) {
    return {
      type: 'unknown',
      message: error.message || '未知错误',
      originalError: error,
    }
  }

  // 其他类型
  return {
    type: 'unknown',
    message: String(error) || '未知错误',
  }
}

/**
 * 类型守卫：检查是否是 AppError
 */
function isAppError(error: unknown): error is AppError {
  return (
    typeof error === 'object' &&
    error !== null &&
    'type' in error &&
    'message' in error
  )
}

/**
 * 类型守卫：检查是否是 Axios 错误
 */
function isAxiosError(error: unknown): error is {
  response?: {
    status?: number
    data?: { detail?: string; message?: string }
  }
  message?: string
} {
  return (
    typeof error === 'object' &&
    error !== null &&
    'isAxiosError' in error
  )
}

/**
 * 错误处理选项
 */
export interface UseErrorHandlerOptions {
  /** 是否显示通知（默认 true） */
  showNotification?: boolean
  /** 自定义通知函数 */
  notify?: (error: AppError) => void
  /** 401 错误处理 */
  onAuthError?: () => void
}

/**
 * 创建错误处理器
 */
export function useErrorHandler(options: UseErrorHandlerOptions = {}) {
  const {
    showNotification = true,
    notify,
    onAuthError,
  } = options

  const lastError = ref<AppError | null>(null)

  /**
   * 处理错误
   */
  function handleError(error: unknown): AppError {
    const appError = parseError(error)
    lastError.value = appError

    // 认证错误特殊处理
    if (appError.type === 'auth' && onAuthError) {
      onAuthError()
    }

    // 显示通知
    if (showNotification) {
      if (notify) {
        notify(appError)
      } else {
        // 默认使用 console
        console.error(`[${appError.type}] ${appError.message}`)
      }
    }

    return appError
  }

  /**
   * 清除错误
   */
  function clearError() {
    lastError.value = null
  }

  /**
   * 包装异步函数，自动处理错误
   */
  async function withErrorHandling<T>(
    fn: () => Promise<T>,
    options?: { silent?: boolean }
  ): Promise<{ data: T | null; error: AppError | null }> {
    try {
      const data = await fn()
      return { data, error: null }
    } catch (e) {
      const error = parseError(e)
      if (!options?.silent) {
        handleError(e)
      }
      return { data: null, error }
    }
  }

  return {
    lastError,
    handleError,
    clearError,
    withErrorHandling,
    parseError,
  }
}

/**
 * 获取用户友好的错误消息
 */
export function getErrorMessage(error: AppError): string {
  switch (error.type) {
    case 'auth':
      return '请先登录'
    case 'network':
      return '网络连接失败，请检查网络'
    case 'validation':
      return error.message || '输入数据有误，请检查'
    case 'business':
      return error.message || '操作失败，请重试'
    default:
      return error.message || '未知错误，请稍后重试'
  }
}
