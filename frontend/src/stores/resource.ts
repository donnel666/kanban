/**
 * 资源URL全局管理Store
 * - 缓存签名URL（图片、附件）
 * - 支持从API响应直接缓存URL
 * - 自动刷新即将过期的URL
 * - 防止重复请求
 * - 响应式URL获取（用于模板绑定）
 * - LRU淘汰策略（100MB内存限制）
 */
import { defineStore } from 'pinia'
import { reactive, ref } from 'vue'
import {
  getTaskImageSignedUrl,
  getAttachmentSignedUrl,
  batchGetTaskImageSignedUrls,
  batchGetAttachmentSignedUrls,
} from '@/api/task'

// 提前刷新时间（秒）- URL过期前30分钟刷新
const REFRESH_BEFORE_SECONDS = 30 * 60

// 缓存内存限制（字节）- 100MB
const MAX_CACHE_SIZE_BYTES = 100 * 1024 * 1024

// 加载中占位URL（用于骨架屏组件判断）
const LOADING_PLACEHOLDER = 'loading://placeholder'

interface CachedResource {
  url: string
  expiresAt: number
  refreshTimer?: ReturnType<typeof setTimeout>
  lastAccess: number  // 最后访问时间，用于LRU
  size: number        // 估算大小
}

export const useResourceStore = defineStore('resource', () => {
  // URL缓存（响应式，模板可以监听变化）
  const imageCache = reactive<Map<number, CachedResource>>(new Map())
  const attachmentCache = reactive<Map<number, CachedResource>>(new Map())
  // 防重复请求
  const pending = new Map<string, Promise<string>>()
  // 缓存版本号（用于触发响应式更新）
  const cacheVersion = ref(0)
  // 当前缓存总大小（响应式）
  const currentCacheSize = ref(0)

  /**
   * 计算缓存条目大小
   */
  function estimateEntrySize(url: string): number {
    // URL字符串大小 + 固定开销
    return url.length * 2 + 200
  }

  /**
   * LRU淘汰：当缓存超过限制时，淘汰最久未访问的条目
   */
  function evictIfNeeded() {
    if (currentCacheSize.value <= MAX_CACHE_SIZE_BYTES) return

    // 合并两个缓存的条目
    const allEntries: Array<{
      type: 'image' | 'attachment'
      id: number
      lastAccess: number
      size: number
    }> = []

    imageCache.forEach((entry, id) => {
      allEntries.push({ type: 'image', id, lastAccess: entry.lastAccess, size: entry.size })
    })
    attachmentCache.forEach((entry, id) => {
      allEntries.push({ type: 'attachment', id, lastAccess: entry.lastAccess, size: entry.size })
    })

    // 按最后访问时间排序（最久未访问的在前）
    allEntries.sort((a, b) => a.lastAccess - b.lastAccess)

    // 淘汰直到缓存大小在限制内
    for (const entry of allEntries) {
      if (currentCacheSize.value <= MAX_CACHE_SIZE_BYTES * 0.8) break  // 留20%余量

      const cache = entry.type === 'image' ? imageCache : attachmentCache
      const cached = cache.get(entry.id)
      if (cached) {
        if (cached.refreshTimer) clearTimeout(cached.refreshTimer)
        cache.delete(entry.id)
        currentCacheSize.value -= cached.size
      }
    }
    cacheVersion.value++
  }

  /**
   * 从API响应中缓存资源URL（避免重复请求）
   * 当后端返回带有url和expires_at的数据时调用
   */
  function cacheFromResponse(
    type: 'image' | 'attachment',
    id: number,
    url: string,
    expiresAt: number
  ) {
    const cache = type === 'image' ? imageCache : attachmentCache
    const now = Math.floor(Date.now() / 1000)

    // 只缓存未过期的URL
    if (expiresAt <= now) return

    const old = cache.get(id)

    // 如果URL相同且未过期，只更新访问时间
    if (old && old.url === url && old.expiresAt === expiresAt) {
      old.lastAccess = Date.now()
      return
    }

    // 清除旧定时器和大小
    if (old) {
      if (old.refreshTimer) clearTimeout(old.refreshTimer)
      currentCacheSize.value -= old.size
    }

    // 设置自动刷新定时器
    const refreshMs = Math.max(0, (expiresAt - now - REFRESH_BEFORE_SECONDS) * 1000)
    const refreshTimer = refreshMs > 0
      ? setTimeout(() => {
          fetchAndCache(type, id).catch(() => {
            // 静默处理定时刷新失败，避免控制台噪音
          })
        }, refreshMs)
      : undefined

    const size = estimateEntrySize(url)
    cache.set(id, { url, expiresAt, refreshTimer, lastAccess: Date.now(), size })
    currentCacheSize.value += size
    cacheVersion.value++

    // 检查是否需要淘汰
    evictIfNeeded()
  }

  /**
   * 批量缓存附件URL（从评论列表等API响应中）
   */
  function cacheAttachmentsFromComments(comments: Array<{
    attachments?: Array<{
      id: number
      url?: string
      expires_at?: number
    }>
  }>) {
    for (const comment of comments) {
      if (comment.attachments) {
        for (const att of comment.attachments) {
          if (att.url && att.expires_at) {
            cacheFromResponse('attachment', att.id, att.url, att.expires_at)
          }
        }
      }
    }
  }

  /**
   * 获取图片URL（异步）
   * 优先返回缓存，缓存无效时发起请求
   */
  async function getImageUrl(id: number): Promise<string> {
    return getUrl('image', id)
  }

  /**
   * 获取附件URL（异步）
   * 优先返回缓存，缓存无效时发起请求
   */
  async function getAttachmentUrl(id: number): Promise<string> {
    return getUrl('attachment', id)
  }

  /**
   * 获取缓存的图片URL（同步，用于模板）
   * 如果缓存不存在，触发异步加载并返回加载占位符
   * 模板应配合骨架屏组件使用（检查 url.startsWith('loading://') 来显示加载状态）
   */
  function getCachedImageUrl(id: number): string {
    // 触发响应式依赖
    void cacheVersion.value
    const cached = imageCache.get(id)
    if (cached && isValid(cached)) {
      cached.lastAccess = Date.now()  // 更新访问时间
      return cached.url
    }
    // 触发异步加载（不阻塞），捕获错误避免未处理的 rejection
    getImageUrl(id).catch(() => {
      // 静默处理，避免控制台噪音
    })
    return LOADING_PLACEHOLDER
  }

  /**
   * 获取缓存的附件URL（同步，用于模板）
   * 如果缓存不存在，触发异步加载并返回加载占位符
   */
  function getCachedAttachmentUrl(id: number): string {
    // 触发响应式依赖
    void cacheVersion.value
    const cached = attachmentCache.get(id)
    if (cached && isValid(cached)) {
      cached.lastAccess = Date.now()  // 更新访问时间
      return cached.url
    }
    // 触发异步加载（不阻塞），捕获错误避免未处理的 rejection
    getAttachmentUrl(id).catch(() => {
      // 静默处理，避免控制台噪音
    })
    return LOADING_PLACEHOLDER
  }

  /**
   * 检查URL是否是加载占位符
   */
  function isLoadingPlaceholder(url: string): boolean {
    return url === LOADING_PLACEHOLDER
  }

  /**
   * 检查缓存是否有效（未过期）
   */
  function isValid(cached: CachedResource): boolean {
    const now = Math.floor(Date.now() / 1000)
    return cached.expiresAt - now > REFRESH_BEFORE_SECONDS
  }

  /**
   * 通用获取URL方法（内部使用）
   */
  async function getUrl(type: 'image' | 'attachment', id: number): Promise<string> {
    const cache = type === 'image' ? imageCache : attachmentCache
    const cached = cache.get(id)

    // 缓存有效，直接返回
    if (cached && isValid(cached)) {
      cached.lastAccess = Date.now()
      return cached.url
    }

    // 已有请求在进行中，等待结果
    const key = `${type}:${id}`
    const pendingReq = pending.get(key)
    if (pendingReq) return pendingReq

    // 发起新请求
    const request = fetchAndCache(type, id)
    pending.set(key, request)
    try {
      return await request
    } finally {
      pending.delete(key)
    }
  }

  /**
   * 获取并缓存URL（内部使用）
   */
  async function fetchAndCache(type: 'image' | 'attachment', id: number): Promise<string> {
    const cache = type === 'image' ? imageCache : attachmentCache
    const response = type === 'image'
      ? await getTaskImageSignedUrl(id)
      : await getAttachmentSignedUrl(id)
    const { url, expires_at } = response.data.data

    // 清除旧定时器和大小
    const old = cache.get(id)
    if (old) {
      if (old.refreshTimer) clearTimeout(old.refreshTimer)
      currentCacheSize.value -= old.size
    }

    // 设置自动刷新
    const now = Math.floor(Date.now() / 1000)
    const refreshMs = Math.max(0, (expires_at - now - REFRESH_BEFORE_SECONDS) * 1000)
    const refreshTimer = refreshMs > 0
      ? setTimeout(() => {
          fetchAndCache(type, id).catch(() => {
            // 静默处理定时刷新失败，避免控制台噪音
          })
        }, refreshMs)
      : undefined

    const size = estimateEntrySize(url)
    cache.set(id, { url, expiresAt: expires_at, refreshTimer, lastAccess: Date.now(), size })
    currentCacheSize.value += size
    cacheVersion.value++

    // 检查是否需要淘汰
    evictIfNeeded()

    return url
  }

  /**
   * 批量预加载图片URL（使用批量API，更高效）
   */
  async function preloadImages(ids: number[]) {
    const uncached = ids.filter(id => {
      const cached = imageCache.get(id)
      return !cached || !isValid(cached)
    })
    if (uncached.length === 0) return

    try {
      const response = await batchGetTaskImageSignedUrls(uncached)
      const { success: results, failed } = response.data.data
      for (const item of results) {
        cacheFromResponse('image', item.id, item.url, item.expires_at)
      }
      // 可选：记录失败的资源（调试用）
      if (failed && failed.length > 0) {
        console.warn('部分图片URL获取失败:', failed)
      }
    } catch (error) {
      // 批量失败时回退到单个请求
      console.warn('批量获取图片URL失败，回退到单个请求', error)
      await Promise.all(uncached.map(id => getImageUrl(id)))
    }
  }

  /**
   * 批量预加载附件URL（使用批量API，更高效）
   */
  async function preloadAttachments(ids: number[]) {
    const uncached = ids.filter(id => {
      const cached = attachmentCache.get(id)
      return !cached || !isValid(cached)
    })
    if (uncached.length === 0) return

    try {
      const response = await batchGetAttachmentSignedUrls(uncached)
      const { success: results, failed } = response.data.data
      for (const item of results) {
        cacheFromResponse('attachment', item.id, item.url, item.expires_at)
      }
      // 可选：记录失败的资源（调试用）
      if (failed && failed.length > 0) {
        console.warn('部分附件URL获取失败:', failed)
      }
    } catch (error) {
      // 批量失败时回退到单个请求
      console.warn('批量获取附件URL失败，回退到单个请求', error)
      await Promise.all(uncached.map(id => getAttachmentUrl(id)))
    }
  }

  /**
   * 清除所有缓存（登出时调用）
   */
  function clearCache() {
    imageCache.forEach(c => c.refreshTimer && clearTimeout(c.refreshTimer))
    attachmentCache.forEach(c => c.refreshTimer && clearTimeout(c.refreshTimer))
    imageCache.clear()
    attachmentCache.clear()
    pending.clear()
    currentCacheSize.value = 0
    cacheVersion.value = 0
  }

  /**
   * 获取缓存统计信息（调试用）
   */
  function getCacheStats() {
    return {
      imageCount: imageCache.size,
      attachmentCount: attachmentCache.size,
      totalSize: currentCacheSize.value,
      maxSize: MAX_CACHE_SIZE_BYTES,
      usagePercent: (currentCacheSize.value / MAX_CACHE_SIZE_BYTES * 100).toFixed(2) + '%',
    }
  }

  return {
    // 缓存（响应式）
    imageCache,
    attachmentCache,
    cacheVersion,
    // 缓存管理
    cacheFromResponse,
    cacheAttachmentsFromComments,
    // 获取URL
    getImageUrl,
    getAttachmentUrl,
    getCachedImageUrl,
    getCachedAttachmentUrl,
    // 工具函数
    isLoadingPlaceholder,
    // 预加载
    preloadImages,
    preloadAttachments,
    // 清理
    clearCache,
    // 调试
    getCacheStats,
  }
})
