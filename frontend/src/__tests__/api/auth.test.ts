/**
 * Auth API测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import axios from 'axios'

// Mock axios
vi.mock('axios', () => {
  const mockAxios = {
    create: vi.fn(() => mockAxios),
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() }
    },
    get: vi.fn(),
    post: vi.fn()
  }
  return { default: mockAxios }
})

// Mock request模块
vi.mock('@/api/request', () => ({
  default: {
    post: vi.fn(),
    get: vi.fn()
  }
}))

import request from '@/api/request'
import { login, getCurrentUser } from '@/api/auth'

describe('Auth API', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('login', () => {
    it('发送正确的登录请求', async () => {
      const mockResponse = {
        data: {
          code: 0,
          data: { access_token: 'token', token_type: 'bearer' }
        }
      }
      vi.mocked(request.post).mockResolvedValue(mockResponse)

      const result = await login({ username: 'test', password: 'pass123' })

      expect(request.post).toHaveBeenCalledWith('/auth/login', {
        username: 'test',
        password: 'pass123'
      })
      expect(result).toEqual(mockResponse)
    })

    it('登录失败抛出错误', async () => {
      vi.mocked(request.post).mockRejectedValue(new Error('登录失败'))

      await expect(login({ username: 'test', password: 'wrong' }))
        .rejects.toThrow('登录失败')
    })
  })

  describe('getCurrentUser', () => {
    it('发送正确的获取用户请求', async () => {
      const mockResponse = {
        data: {
          code: 0,
          data: {
            id: 1,
            username: 'test',
            display_name: '测试用户',
            role: 'member',
            is_active: true
          }
        }
      }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      const result = await getCurrentUser()

      expect(request.get).toHaveBeenCalledWith('/auth/me')
      expect(result).toEqual(mockResponse)
    })
  })
})
