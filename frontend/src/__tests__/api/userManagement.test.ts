/**
 * UserManagement API测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// Mock request模块
vi.mock('@/api/request', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn()
  }
}))

import request from '@/api/request'
import {
  getUsers,
  createUser,
  getUser,
  updateUser,
  updateUserStatus,
  resetUserPassword
} from '@/api/userManagement'

describe('UserManagement API', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('getUsers', () => {
    it('获取用户列表默认参数', async () => {
      const mockResponse = { data: { code: 0, data: { items: [], meta: {} } } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      await getUsers()

      expect(request.get).toHaveBeenCalledWith('/users', {
        params: { page: 1, page_size: 20, q: '' }
      })
    })

    it('获取用户列表指定参数', async () => {
      const mockResponse = { data: { code: 0, data: { items: [], meta: {} } } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      await getUsers(2, 10, 'admin')

      expect(request.get).toHaveBeenCalledWith('/users', {
        params: { page: 2, page_size: 10, q: 'admin' }
      })
    })
  })

  describe('createUser', () => {
    it('创建用户', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.post).mockResolvedValue(mockResponse)

      await createUser({
        username: 'newuser',
        password: 'password123',
        display_name: '新用户'
      })

      expect(request.post).toHaveBeenCalledWith('/users', {
        username: 'newuser',
        password: 'password123',
        display_name: '新用户'
      })
    })
  })

  describe('getUser', () => {
    it('获取用户详情', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      await getUser(1)

      expect(request.get).toHaveBeenCalledWith('/users/1')
    })
  })

  describe('updateUser', () => {
    it('更新用户', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.put).mockResolvedValue(mockResponse)

      await updateUser(1, { display_name: '新名称' })

      expect(request.put).toHaveBeenCalledWith('/users/1', { display_name: '新名称' })
    })
  })

  describe('updateUserStatus', () => {
    it('更新用户状态', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.put).mockResolvedValue(mockResponse)

      await updateUserStatus(1, { is_active: false })

      expect(request.put).toHaveBeenCalledWith('/users/1/status', { is_active: false })
    })
  })

  describe('resetUserPassword', () => {
    it('重置用户密码', async () => {
      const mockResponse = { data: { code: 0 } }
      vi.mocked(request.put).mockResolvedValue(mockResponse)

      await resetUserPassword(1, { password: 'newpassword' })

      expect(request.put).toHaveBeenCalledWith('/users/1/password', {
        password: 'newpassword'
      })
    })
  })
})
