import { describe, it, expect, vi, beforeEach } from 'vitest'
import {
  parseError,
  useErrorHandler,
  getErrorMessage,
  type AppError,
} from '@/composables/useErrorHandler'

describe('useErrorHandler', () => {
  describe('parseError', () => {
    it('should return AppError as is', () => {
      const appError: AppError = {
        type: 'business',
        message: 'Test error',
      }
      const result = parseError(appError)
      expect(result).toEqual(appError)
    })

    it('should parse Axios error with 401 status', () => {
      const axiosError = {
        isAxiosError: true,
        response: {
          status: 401,
          data: { message: 'Unauthorized' },
        },
        message: 'Request failed',
      }
      const result = parseError(axiosError)
      expect(result.type).toBe('auth')
      expect(result.statusCode).toBe(401)
    })

    it('should parse Axios error with 400 status', () => {
      const axiosError = {
        isAxiosError: true,
        response: {
          status: 400,
          data: { detail: 'Bad request' },
        },
      }
      const result = parseError(axiosError)
      expect(result.type).toBe('validation')
      expect(result.message).toBe('Bad request')
    })

    it('should parse Axios error with 422 status', () => {
      const axiosError = {
        isAxiosError: true,
        response: {
          status: 422,
          data: { message: 'Validation error' },
        },
      }
      const result = parseError(axiosError)
      expect(result.type).toBe('validation')
    })

    it('should parse Axios error with 403 status as business error', () => {
      const axiosError = {
        isAxiosError: true,
        response: {
          status: 403,
          data: { message: 'Forbidden' },
        },
      }
      const result = parseError(axiosError)
      expect(result.type).toBe('business')
    })

    it('should parse Axios error with 500 status as network error', () => {
      const axiosError = {
        isAxiosError: true,
        response: {
          status: 500,
          data: { message: 'Server error' },
        },
      }
      const result = parseError(axiosError)
      expect(result.type).toBe('network')
    })

    it('should parse Axios error without response', () => {
      const axiosError = {
        isAxiosError: true,
        message: 'Network Error',
      }
      const result = parseError(axiosError)
      expect(result.type).toBe('network')
      expect(result.message).toBe('Network Error')
    })

    it('should parse regular Error', () => {
      const error = new Error('Test error')
      const result = parseError(error)
      expect(result.type).toBe('unknown')
      expect(result.message).toBe('Test error')
      expect(result.originalError).toBe(error)
    })

    it('should parse string error', () => {
      const result = parseError('String error')
      expect(result.type).toBe('unknown')
      expect(result.message).toBe('String error')
    })

    it('should handle null error', () => {
      const result = parseError(null)
      expect(result.type).toBe('unknown')
    })
  })

  describe('useErrorHandler', () => {
    beforeEach(() => {
      vi.clearAllMocks()
    })

    it('should handle error and update lastError', () => {
      const { handleError, lastError } = useErrorHandler({ showNotification: false })
      const error = new Error('Test error')

      handleError(error)

      expect(lastError.value).not.toBeNull()
      expect(lastError.value?.message).toBe('Test error')
    })

    it('should clear error', () => {
      const { handleError, clearError, lastError } = useErrorHandler({ showNotification: false })

      handleError(new Error('Test'))
      expect(lastError.value).not.toBeNull()

      clearError()
      expect(lastError.value).toBeNull()
    })

    it('should call onAuthError for auth errors', () => {
      const onAuthError = vi.fn()
      const { handleError } = useErrorHandler({
        showNotification: false,
        onAuthError,
      })

      const axiosError = {
        isAxiosError: true,
        response: { status: 401 },
      }

      handleError(axiosError)

      expect(onAuthError).toHaveBeenCalled()
    })

    it('should call custom notify function', () => {
      const notify = vi.fn()
      const { handleError } = useErrorHandler({
        showNotification: true,
        notify,
      })

      handleError(new Error('Test'))

      expect(notify).toHaveBeenCalled()
    })

    it('should use console.error when no notify function', () => {
      const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
      const { handleError } = useErrorHandler({ showNotification: true })

      handleError(new Error('Test'))

      expect(consoleSpy).toHaveBeenCalled()
      consoleSpy.mockRestore()
    })

    it('should not show notification when showNotification is false', () => {
      const notify = vi.fn()
      const { handleError } = useErrorHandler({
        showNotification: false,
        notify,
      })

      handleError(new Error('Test'))

      expect(notify).not.toHaveBeenCalled()
    })

    describe('withErrorHandling', () => {
      it('should return data on success', async () => {
        const { withErrorHandling } = useErrorHandler({ showNotification: false })

        const result = await withErrorHandling(async () => 'success')

        expect(result.data).toBe('success')
        expect(result.error).toBeNull()
      })

      it('should return error on failure', async () => {
        const { withErrorHandling } = useErrorHandler({ showNotification: false })

        const result = await withErrorHandling(async () => {
          throw new Error('Failed')
        })

        expect(result.data).toBeNull()
        expect(result.error).not.toBeNull()
        expect(result.error?.message).toBe('Failed')
      })

      it('should not call handleError when silent', async () => {
        const notify = vi.fn()
        const { withErrorHandling } = useErrorHandler({
          showNotification: true,
          notify,
        })

        await withErrorHandling(
          async () => {
            throw new Error('Failed')
          },
          { silent: true }
        )

        expect(notify).not.toHaveBeenCalled()
      })
    })
  })

  describe('getErrorMessage', () => {
    it('should return auth message for auth error', () => {
      const error: AppError = { type: 'auth', message: '' }
      expect(getErrorMessage(error)).toBe('请先登录')
    })

    it('should return network message for network error', () => {
      const error: AppError = { type: 'network', message: '' }
      expect(getErrorMessage(error)).toBe('网络连接失败，请检查网络')
    })

    it('should return custom message for validation error', () => {
      const error: AppError = { type: 'validation', message: '字段不能为空' }
      expect(getErrorMessage(error)).toBe('字段不能为空')
    })

    it('should return default message for validation error without message', () => {
      const error: AppError = { type: 'validation', message: '' }
      expect(getErrorMessage(error)).toBe('输入数据有误，请检查')
    })

    it('should return custom message for business error', () => {
      const error: AppError = { type: 'business', message: '操作被拒绝' }
      expect(getErrorMessage(error)).toBe('操作被拒绝')
    })

    it('should return default message for unknown error', () => {
      const error: AppError = { type: 'unknown', message: '' }
      expect(getErrorMessage(error)).toBe('未知错误，请稍后重试')
    })
  })
})
