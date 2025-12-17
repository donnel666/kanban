/**
 * App Store测试
 */
import { describe, it, expect, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useAppStore } from '@/stores/app'

describe('useAppStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  describe('初始状态', () => {
    it('loading初始为false', () => {
      const store = useAppStore()
      expect(store.loading).toBe(false)
    })
  })

  describe('setLoading', () => {
    it('设置loading状态为true', () => {
      const store = useAppStore()
      
      store.setLoading(true)
      expect(store.loading).toBe(true)
    })

    it('设置loading状态为false', () => {
      const store = useAppStore()
      
      store.setLoading(true)
      store.setLoading(false)
      expect(store.loading).toBe(false)
    })
  })
})
