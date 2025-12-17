/**
 * UserManagement Store测试
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useUserManagementStore } from '@/stores/userManagement'

// Mock API模块
vi.mock('@/api/userManagement', () => ({
  getUsers: vi.fn(),
  createUser: vi.fn(),
  updateUser: vi.fn(),
  updateUserStatus: vi.fn(),
  resetUserPassword: vi.fn()
}))

import * as userManagementApi from '@/api/userManagement'

describe('useUserManagementStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('初始状态', () => {
    it('users初始为空数组', () => {
      const store = useUserManagementStore()
      expect(store.users).toEqual([])
    })

    it('loading初始为false', () => {
      const store = useUserManagementStore()
      expect(store.loading).toBe(false)
    })

    it('pagination初始值正确', () => {
      const store = useUserManagementStore()
      expect(store.pagination).toEqual({
        page: 1,
        page_size: 20,
        total: 0,
        total_pages: 1
      })
    })
  })

  describe('fetchUsers', () => {
    it('成功获取用户列表', async () => {
      const mockUsers = [
        { id: 1, username: 'user1', display_name: '用户1', role: 'member', is_active: true }
      ]
      vi.mocked(userManagementApi.getUsers).mockResolvedValue({
        data: { 
          code: 0, 
          data: { 
            items: mockUsers,
            meta: { page: 1, page_size: 20, total: 1, total_pages: 1 }
          } 
        }
      } as any)

      const store = useUserManagementStore()
      await store.fetchUsers()

      expect(store.users).toEqual(mockUsers)
      expect(store.pagination.total).toBe(1)
    })

    it('设置加载状态', async () => {
      vi.mocked(userManagementApi.getUsers).mockResolvedValue({
        data: { 
          code: 0, 
          data: { items: [], meta: { page: 1, page_size: 20, total: 0, total_pages: 0 } } 
        }
      } as any)

      const store = useUserManagementStore()
      const promise = store.fetchUsers()
      
      expect(store.loading).toBe(true)
      await promise
      expect(store.loading).toBe(false)
    })
  })

  describe('addUser', () => {
    it('成功创建用户', async () => {
      const newUser = { id: 1, username: 'new', display_name: '新用户' }
      vi.mocked(userManagementApi.createUser).mockResolvedValue({
        data: { code: 0, data: newUser }
      } as any)

      const store = useUserManagementStore()
      await store.addUser({
        username: 'new',
        password: 'password123',
        display_name: '新用户'
      })

      expect(userManagementApi.createUser).toHaveBeenCalled()
    })
  })

  describe('editUser', () => {
    it('成功更新用户', async () => {
      const updatedUser = { id: 1, username: 'user1', display_name: '更新名称' }
      vi.mocked(userManagementApi.updateUser).mockResolvedValue({
        data: { code: 0, data: updatedUser }
      } as any)

      const store = useUserManagementStore()
      store.users = [{ id: 1, username: 'user1', display_name: '原名称' } as any]
      
      await store.editUser(1, { display_name: '更新名称' })

      expect(store.users[0].display_name).toBe('更新名称')
    })
  })

  describe('toggleUserStatus', () => {
    it('切换用户状态', async () => {
      vi.mocked(userManagementApi.updateUserStatus).mockResolvedValue({
        data: { code: 0, data: { id: 1, is_active: false } }
      } as any)

      const store = useUserManagementStore()
      store.users = [{ id: 1, is_active: true } as any]
      
      await store.toggleUserStatus(1, false)

      expect(store.users[0].is_active).toBe(false)
    })
  })

  describe('resetPassword', () => {
    it('重置用户密码', async () => {
      vi.mocked(userManagementApi.resetUserPassword).mockResolvedValue({
        data: { code: 0 }
      } as any)

      const store = useUserManagementStore()
      await store.resetPassword(1, 'newpassword')

      expect(userManagementApi.resetUserPassword).toHaveBeenCalledWith(1, {
        password: 'newpassword'
      })
    })
  })
})
