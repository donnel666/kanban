/**
 * System Store测试
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useSystemStore } from '@/stores/system'

// Mock API模块
vi.mock('@/api/system', () => ({
  getSystemStatus: vi.fn()
}))

import * as systemApi from '@/api/system'

describe('useSystemStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('初始状态', () => {
    it('activated初始为null', () => {
      const store = useSystemStore()
      expect(store.activated).toBe(null)
    })

    it('checking初始为false', () => {
      const store = useSystemStore()
      expect(store.checking).toBe(false)
    })
  })

  describe('checkActivationStatus', () => {
    it('系统已激活返回true', async () => {
      vi.mocked(systemApi.getSystemStatus).mockResolvedValue({
        data: { code: 0, data: { activated: true } }
      } as any)

      const store = useSystemStore()
      const result = await store.checkActivationStatus()

      expect(result).toBe(true)
      expect(store.activated).toBe(true)
    })

    it('系统未激活返回false', async () => {
      vi.mocked(systemApi.getSystemStatus).mockResolvedValue({
        data: { code: 0, data: { activated: false } }
      } as any)

      const store = useSystemStore()
      const result = await store.checkActivationStatus()

      expect(result).toBe(false)
      expect(store.activated).toBe(false)
    })

    it('请求失败返回false', async () => {
      vi.mocked(systemApi.getSystemStatus).mockRejectedValue(new Error('网络错误'))

      const store = useSystemStore()
      const result = await store.checkActivationStatus()

      expect(result).toBe(false)
    })

    it('已知状态时直接返回缓存值', async () => {
      const store = useSystemStore()
      store.setActivated(true)
      
      const result = await store.checkActivationStatus()
      
      expect(result).toBe(true)
      expect(systemApi.getSystemStatus).not.toHaveBeenCalled()
    })
  })

  describe('setActivated', () => {
    it('正确设置激活状态', () => {
      const store = useSystemStore()
      store.setActivated(true)
      expect(store.activated).toBe(true)
    })
  })

  describe('resetStatus', () => {
    it('重置状态为null', () => {
      const store = useSystemStore()
      store.setActivated(true)
      store.resetStatus()
      expect(store.activated).toBe(null)
    })
  })
})
