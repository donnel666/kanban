/**
 * System API测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// Mock request模块
vi.mock('@/api/request', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn()
  }
}))

import request from '@/api/request'
import { getSystemStatus, activateSystem } from '@/api/system'

describe('System API', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('getSystemStatus', () => {
    it('获取系统状态', async () => {
      const mockResponse = { data: { code: 0, data: { activated: true } } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      const result = await getSystemStatus()

      expect(request.get).toHaveBeenCalledWith('/system/status')
      expect(result).toEqual(mockResponse)
    })
  })

  describe('activateSystem', () => {
    it('激活系统', async () => {
      const mockResponse = { 
        data: { 
          code: 0, 
          data: { access_token: 'token', token_type: 'bearer' } 
        } 
      }
      vi.mocked(request.post).mockResolvedValue(mockResponse)

      const result = await activateSystem({
        username: 'admin',
        password: 'password123',
        display_name: '管理员'
      })

      expect(request.post).toHaveBeenCalledWith('/system/activate', {
        username: 'admin',
        password: 'password123',
        display_name: '管理员'
      })
      expect(result).toEqual(mockResponse)
    })
  })
})
