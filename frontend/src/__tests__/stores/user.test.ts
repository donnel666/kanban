/**
 * 用户Store测试
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useUserStore } from '@/stores/user'
import { tokenKey, tokenExpireKey } from '@/config'

describe('useUserStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    // 清理localStorage
    localStorage.clear()
    vi.clearAllMocks()
  })

  describe('初始状态', () => {
    it('用户信息初始为null', () => {
      const store = useUserStore()
      expect(store.userInfo).toBeNull()
    })

    it('未登录时isLoggedIn为false', () => {
      const store = useUserStore()
      expect(store.isLoggedIn).toBe(false)
    })

    it('未登录时isAdmin为false', () => {
      const store = useUserStore()
      expect(store.isAdmin).toBe(false)
    })
  })

  describe('Token管理', () => {
    it('setToken正确保存到localStorage', () => {
      const store = useUserStore()
      store.setToken('test-token', '2099-01-01T00:00:00.000Z')
      expect(localStorage.getItem(tokenKey)).toBe('test-token')
      expect(localStorage.getItem(tokenExpireKey)).toBe('2099-01-01T00:00:00.000Z')
    })

    it('getToken从localStorage获取', () => {
      localStorage.setItem(tokenKey, 'saved-token')
      localStorage.setItem(tokenExpireKey, '2099-01-01T00:00:00.000Z')
      const store = useUserStore()
      expect(store.getToken()).toBe('saved-token')
    })

    it('clearToken清除localStorage中的token', () => {
      localStorage.setItem(tokenKey, 'to-be-cleared')
      localStorage.setItem(tokenExpireKey, '2099-01-01T00:00:00.000Z')
      const store = useUserStore()
      store.clearToken()
      expect(localStorage.getItem(tokenKey)).toBeNull()
      expect(localStorage.getItem(tokenExpireKey)).toBeNull()
    })

    it('有token时isLoggedIn为true', () => {
      localStorage.setItem(tokenKey, 'valid-token')
      localStorage.setItem(tokenExpireKey, '2099-01-01T00:00:00.000Z')
      const store = useUserStore()
      expect(store.isLoggedIn).toBe(true)
    })

    it('过期token会被清理并视为未登录', () => {
      localStorage.setItem(tokenKey, 'expired-token')
      localStorage.setItem(tokenExpireKey, '2000-01-01T00:00:00.000Z')
      const store = useUserStore()
      expect(store.getToken()).toBeNull()
      expect(localStorage.getItem(tokenKey)).toBeNull()
      expect(store.isLoggedIn).toBe(false)
    })
  })

  describe('用户信息', () => {
    it('setUserInfo正确设置用户信息', () => {
      const store = useUserStore()
      const userInfo = {
        id: 1,
        username: 'testuser',
        displayName: '测试用户',
        role: 'member' as const,
        isActive: true,
        avatarUrl: null
      }
      store.setUserInfo(userInfo)
      expect(store.userInfo).toEqual(userInfo)
    })

    it('管理员角色时isAdmin为true', () => {
      const store = useUserStore()
      store.setUserInfo({
        id: 1,
        username: 'admin',
        displayName: '管理员',
        role: 'admin',
        isActive: true,
        avatarUrl: null
      })
      expect(store.isAdmin).toBe(true)
    })

    it('普通成员角色时isAdmin为false', () => {
      const store = useUserStore()
      store.setUserInfo({
        id: 1,
        username: 'member',
        displayName: '成员',
        role: 'member',
        isActive: true,
        avatarUrl: null
      })
      expect(store.isAdmin).toBe(false)
    })
  })

  describe('登出', () => {
    it('logout清除token和用户信息', () => {
      const store = useUserStore()
      localStorage.setItem(tokenKey, 'to-be-cleared')
      localStorage.setItem(tokenExpireKey, '2099-01-01T00:00:00.000Z')
      store.setUserInfo({
        id: 1,
        username: 'test',
        displayName: '测试',
        role: 'member',
        isActive: true,
        avatarUrl: null
      })
      
      store.logout()
      
      expect(localStorage.getItem(tokenKey)).toBeNull()
      expect(store.userInfo).toBeNull()
    })
  })
})
