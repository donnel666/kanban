import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useResourceStore } from '@/stores/resource'

// Mock API functions
vi.mock('@/api/task', () => ({
  getTaskImageSignedUrl: vi.fn(),
  getAttachmentSignedUrl: vi.fn(),
  batchGetTaskImageSignedUrls: vi.fn(),
  batchGetAttachmentSignedUrls: vi.fn(),
}))

import {
  getTaskImageSignedUrl,
  getAttachmentSignedUrl,
  batchGetTaskImageSignedUrls,
  batchGetAttachmentSignedUrls,
} from '@/api/task'

describe('resource store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.useFakeTimers()
    vi.clearAllMocks()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  describe('cacheFromResponse', () => {
    it('should cache valid URL', () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600 // 1 hour from now

      store.cacheFromResponse('image', 1, '/api/images/1?token=abc', expiresAt)

      expect(store.imageCache.get(1)).toBeDefined()
      expect(store.imageCache.get(1)?.url).toBe('/api/images/1?token=abc')
    })

    it('should not cache expired URL', () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now - 100 // Already expired

      store.cacheFromResponse('image', 1, '/api/images/1?token=abc', expiresAt)

      expect(store.imageCache.get(1)).toBeUndefined()
    })

    it('should cache attachment URL', () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600

      store.cacheFromResponse('attachment', 1, '/api/attachments/1?token=abc', expiresAt)

      expect(store.attachmentCache.get(1)).toBeDefined()
      expect(store.attachmentCache.get(1)?.url).toBe('/api/attachments/1?token=abc')
    })

    it('should update access time for same URL', () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600

      store.cacheFromResponse('image', 1, '/api/images/1?token=abc', expiresAt)
      const firstAccess = store.imageCache.get(1)?.lastAccess

      vi.advanceTimersByTime(1000)
      store.cacheFromResponse('image', 1, '/api/images/1?token=abc', expiresAt)
      const secondAccess = store.imageCache.get(1)?.lastAccess

      expect(secondAccess).toBeGreaterThan(firstAccess!)
    })
  })

  describe('cacheAttachmentsFromComments', () => {
    it('should cache attachments from comments', () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600

      const comments = [
        {
          attachments: [
            { id: 1, url: '/api/attachments/1?token=a', expires_at: expiresAt },
            { id: 2, url: '/api/attachments/2?token=b', expires_at: expiresAt },
          ],
        },
        {
          attachments: [
            { id: 3, url: '/api/attachments/3?token=c', expires_at: expiresAt },
          ],
        },
      ]

      store.cacheAttachmentsFromComments(comments)

      expect(store.attachmentCache.get(1)).toBeDefined()
      expect(store.attachmentCache.get(2)).toBeDefined()
      expect(store.attachmentCache.get(3)).toBeDefined()
    })

    it('should skip attachments without URL', () => {
      const store = useResourceStore()

      const comments = [
        {
          attachments: [
            { id: 1 }, // No URL
          ],
        },
      ]

      store.cacheAttachmentsFromComments(comments)

      expect(store.attachmentCache.get(1)).toBeUndefined()
    })

    it('should handle comments without attachments', () => {
      const store = useResourceStore()

      const comments = [
        {}, // No attachments property
        { attachments: undefined },
      ]

      store.cacheAttachmentsFromComments(comments as any)

      expect(store.attachmentCache.size).toBe(0)
    })
  })

  describe('getImageUrl', () => {
    it('should return cached URL if valid', async () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600

      store.cacheFromResponse('image', 1, '/api/images/1?token=abc', expiresAt)

      const url = await store.getImageUrl(1)

      expect(url).toBe('/api/images/1?token=abc')
      expect(getTaskImageSignedUrl).not.toHaveBeenCalled()
    })

    it('should fetch URL if not cached', async () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)

      vi.mocked(getTaskImageSignedUrl).mockResolvedValue({
        data: {
          data: {
            url: '/api/images/1?token=new',
            expires_at: now + 3600,
          },
        },
      } as any)

      const url = await store.getImageUrl(1)

      expect(url).toBe('/api/images/1?token=new')
      expect(getTaskImageSignedUrl).toHaveBeenCalledWith(1)
    })

    it('should not make duplicate requests', async () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)

      let resolvePromise: (value: any) => void
      const promise = new Promise(resolve => {
        resolvePromise = resolve
      })

      vi.mocked(getTaskImageSignedUrl).mockReturnValue(promise as any)

      // Start two requests simultaneously
      const request1 = store.getImageUrl(1)
      const request2 = store.getImageUrl(1)

      // Resolve the API call
      resolvePromise!({
        data: {
          data: {
            url: '/api/images/1?token=new',
            expires_at: now + 3600,
          },
        },
      })

      const [url1, url2] = await Promise.all([request1, request2])

      expect(url1).toBe('/api/images/1?token=new')
      expect(url2).toBe('/api/images/1?token=new')
      expect(getTaskImageSignedUrl).toHaveBeenCalledTimes(1)
    })
  })

  describe('getAttachmentUrl', () => {
    it('should fetch attachment URL', async () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)

      vi.mocked(getAttachmentSignedUrl).mockResolvedValue({
        data: {
          data: {
            url: '/api/attachments/1?token=new',
            expires_at: now + 3600,
          },
        },
      } as any)

      const url = await store.getAttachmentUrl(1)

      expect(url).toBe('/api/attachments/1?token=new')
      expect(getAttachmentSignedUrl).toHaveBeenCalledWith(1)
    })
  })

  describe('getCachedImageUrl', () => {
    it('should return cached URL if valid', () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600

      store.cacheFromResponse('image', 1, '/api/images/1?token=abc', expiresAt)

      const url = store.getCachedImageUrl(1)

      expect(url).toBe('/api/images/1?token=abc')
    })

    it('should return loading placeholder if not cached', () => {
      const store = useResourceStore()

      vi.mocked(getTaskImageSignedUrl).mockResolvedValue({
        data: { data: { url: '/api/images/1', expires_at: Date.now() / 1000 + 3600 } },
      } as any)

      const url = store.getCachedImageUrl(1)

      expect(url).toBe('loading://placeholder')
    })
  })

  describe('getCachedAttachmentUrl', () => {
    it('should return cached URL if valid', () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600

      store.cacheFromResponse('attachment', 1, '/api/attachments/1?token=abc', expiresAt)

      const url = store.getCachedAttachmentUrl(1)

      expect(url).toBe('/api/attachments/1?token=abc')
    })

    it('should return loading placeholder if not cached', () => {
      const store = useResourceStore()

      vi.mocked(getAttachmentSignedUrl).mockResolvedValue({
        data: { data: { url: '/api/attachments/1', expires_at: Date.now() / 1000 + 3600 } },
      } as any)

      const url = store.getCachedAttachmentUrl(1)

      expect(url).toBe('loading://placeholder')
    })
  })

  describe('isLoadingPlaceholder', () => {
    it('should return true for loading placeholder', () => {
      const store = useResourceStore()
      expect(store.isLoadingPlaceholder('loading://placeholder')).toBe(true)
    })

    it('should return false for real URL', () => {
      const store = useResourceStore()
      expect(store.isLoadingPlaceholder('/api/images/1?token=abc')).toBe(false)
    })
  })

  describe('preloadImages', () => {
    it('should batch fetch uncached images', async () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)

      vi.mocked(batchGetTaskImageSignedUrls).mockResolvedValue({
        data: {
          data: {
            success: [
              { id: 1, url: '/api/images/1?token=a', expires_at: now + 3600 },
              { id: 2, url: '/api/images/2?token=b', expires_at: now + 3600 },
            ],
            failed: [],
          },
        },
      } as any)

      await store.preloadImages([1, 2])

      expect(batchGetTaskImageSignedUrls).toHaveBeenCalledWith([1, 2])
      expect(store.imageCache.get(1)).toBeDefined()
      expect(store.imageCache.get(2)).toBeDefined()
    })

    it('should skip already cached images', async () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600

      store.cacheFromResponse('image', 1, '/api/images/1?token=cached', expiresAt)

      vi.mocked(batchGetTaskImageSignedUrls).mockResolvedValue({
        data: {
          data: {
            success: [{ id: 2, url: '/api/images/2?token=b', expires_at: expiresAt }],
            failed: [],
          },
        },
      } as any)

      await store.preloadImages([1, 2])

      expect(batchGetTaskImageSignedUrls).toHaveBeenCalledWith([2])
    })

    it('should do nothing if all images are cached', async () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600

      store.cacheFromResponse('image', 1, '/api/images/1?token=a', expiresAt)
      store.cacheFromResponse('image', 2, '/api/images/2?token=b', expiresAt)

      await store.preloadImages([1, 2])

      expect(batchGetTaskImageSignedUrls).not.toHaveBeenCalled()
    })

    it('should fallback to individual requests on batch failure', async () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)

      // Mock console.warn 以抑制预期的警告日志
      const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {})

      vi.mocked(batchGetTaskImageSignedUrls).mockRejectedValue(new Error('Batch failed'))
      vi.mocked(getTaskImageSignedUrl).mockResolvedValue({
        data: { data: { url: '/api/images/1?token=a', expires_at: now + 3600 } },
      } as any)

      await store.preloadImages([1])

      expect(getTaskImageSignedUrl).toHaveBeenCalledWith(1)
      expect(warnSpy).toHaveBeenCalledWith('批量获取图片URL失败，回退到单个请求', expect.any(Error))

      warnSpy.mockRestore()
    })
  })

  describe('preloadAttachments', () => {
    it('should batch fetch uncached attachments', async () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)

      vi.mocked(batchGetAttachmentSignedUrls).mockResolvedValue({
        data: {
          data: {
            success: [
              { id: 1, url: '/api/attachments/1?token=a', expires_at: now + 3600 },
            ],
            failed: [],
          },
        },
      } as any)

      await store.preloadAttachments([1])

      expect(batchGetAttachmentSignedUrls).toHaveBeenCalledWith([1])
      expect(store.attachmentCache.get(1)).toBeDefined()
    })
  })

  describe('clearCache', () => {
    it('should clear all caches', () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600

      store.cacheFromResponse('image', 1, '/api/images/1?token=a', expiresAt)
      store.cacheFromResponse('attachment', 1, '/api/attachments/1?token=a', expiresAt)

      store.clearCache()

      expect(store.imageCache.size).toBe(0)
      expect(store.attachmentCache.size).toBe(0)
    })
  })

  describe('getCacheStats', () => {
    it('should return cache statistics', () => {
      const store = useResourceStore()
      const now = Math.floor(Date.now() / 1000)
      const expiresAt = now + 3600

      store.cacheFromResponse('image', 1, '/api/images/1?token=a', expiresAt)
      store.cacheFromResponse('attachment', 1, '/api/attachments/1?token=a', expiresAt)

      const stats = store.getCacheStats()

      expect(stats.imageCount).toBe(1)
      expect(stats.attachmentCount).toBe(1)
      expect(stats.totalSize).toBeGreaterThan(0)
    })
  })
})
