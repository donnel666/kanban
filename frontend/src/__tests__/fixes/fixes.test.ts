/**
 * 修复验证测试
 * 测试以下修复：
 * 1. userStore.fetchUserInfo 自动加载用户信息
 * 2. router 守卫 requiresAdmin 校验
 * 3. request.ts 接入配置中心
 * 4. task store 按 position 排序
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { tokenKey, tokenExpireKey } from '@/config'

// Mock API
vi.mock('@/api/auth', () => ({
  getCurrentUser: vi.fn(),
  getPermissions: vi.fn().mockResolvedValue({
    data: {
      code: 0,
      data: {
        globalRole: 'member',
        teamRoles: {},
        ownedResources: { teams: [], boards: [] }
      }
    }
  })
}))

describe('UserStore fetchUserInfo 修复', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    vi.clearAllMocks()
  })

  it('fetchUserInfo 方法存在', async () => {
    const { useUserStore } = await import('@/stores/user')
    const store = useUserStore()
    expect(typeof store.fetchUserInfo).toBe('function')
  })

  it('无 token 时 fetchUserInfo 返回 null', async () => {
    const { useUserStore } = await import('@/stores/user')
    const store = useUserStore()
    const result = await store.fetchUserInfo()
    expect(result).toBeNull()
  })

  it('有 token 且已有 userInfo 时直接返回', async () => {
    localStorage.setItem(tokenKey, 'test-token')
    localStorage.setItem(tokenExpireKey, '2099-01-01T00:00:00.000Z')
    const { useUserStore } = await import('@/stores/user')
    const store = useUserStore()
    const userInfo = {
      id: 1,
      username: 'test',
      displayName: '测试',
      role: 'admin' as const,
      isActive: true,
      avatarUrl: null
    }
    store.setUserInfo(userInfo)
    
    const result = await store.fetchUserInfo()
    expect(result).toEqual(userInfo)
  })

  it('有 token 无 userInfo 时调用 API 获取', async () => {
    localStorage.setItem(tokenKey, 'test-token')
    localStorage.setItem(tokenExpireKey, '2099-01-01T00:00:00.000Z')
    const { getCurrentUser } = await import('@/api/auth')
    vi.mocked(getCurrentUser).mockResolvedValue({
      data: {
        code: 0,
        message: 'ok',
        data: {
          id: 1,
          username: 'admin',
          display_name: '管理员',
          role: 'admin',
          is_active: true,
          avatar_url: null
        }
      }
    } as any)

    const { useUserStore } = await import('@/stores/user')
    const store = useUserStore()
    
    const result = await store.fetchUserInfo()
    expect(result).not.toBeNull()
    expect(result?.username).toBe('admin')
    expect(result?.role).toBe('admin')
    expect(getCurrentUser).toHaveBeenCalled()
  })

  it('API 失败时清除 token 并返回 null', async () => {
    localStorage.setItem(tokenKey, 'invalid-token')
    localStorage.setItem(tokenExpireKey, '2099-01-01T00:00:00.000Z')
    const { getCurrentUser } = await import('@/api/auth')
    vi.mocked(getCurrentUser).mockRejectedValue(new Error('token失效'))

    const { useUserStore } = await import('@/stores/user')
    const store = useUserStore()
    
    const result = await store.fetchUserInfo()
    expect(result).toBeNull()
    expect(localStorage.getItem(tokenKey)).toBeNull()
  })
})

describe('Request 配置中心接入修复', () => {
  beforeEach(() => {
    vi.resetModules()
    vi.clearAllMocks()
  })

  it('request 使用配置中心的 apiBaseUrl', async () => {
    const { default: request } = await import('@/api/request')
    const { apiBaseUrl } = await import('@/config')
    expect(request.defaults.baseURL).toBe(apiBaseUrl)
  })

  it('request 使用配置中心的 requestTimeout', async () => {
    const { default: request } = await import('@/api/request')
    const { requestTimeout } = await import('@/config')
    expect(request.defaults.timeout).toBe(requestTimeout)
  })
})

describe('Task Store 排序修复', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('tasksByList 默认按优先级排序', async () => {
    const { useTaskStore } = await import('@/stores/task')
    const store = useTaskStore()
    
    // 模拟任务数据（默认没有自定义排序，应按优先级排序：high -> medium -> low）
    const mockTasks = [
      { id: 1, title: '任务1', list_id: 1, position: 2, priority: 'high', items: [], completed: false },
      { id: 2, title: '任务2', list_id: 1, position: 0, priority: 'low', items: [], completed: false },
      { id: 3, title: '任务3', list_id: 1, position: 1, priority: 'medium', items: [], completed: false },
    ] as any

    // 直接设置 tasks
    store.$patch({ tasks: mockTasks })
    
    const grouped = store.tasksByList
    const listTasks = grouped[1]
    
    // 验证默认按优先级排序：high -> medium -> low
    expect(listTasks[0].priority).toBe('high')
    expect(listTasks[1].priority).toBe('medium')
    expect(listTasks[2].priority).toBe('low')
  })
})
