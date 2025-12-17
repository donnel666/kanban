/**
 * Router测试 - 全面覆盖导航守卫逻辑
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { createRouter, createWebHistory, type Router } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'

// 模拟localStorage
const localStorageMock = (() => {
  let store: Record<string, string> = {}
  return {
    getItem: vi.fn((key: string) => store[key] || null),
    setItem: vi.fn((key: string, value: string) => { store[key] = value }),
    removeItem: vi.fn((key: string) => { delete store[key] }),
    clear: vi.fn(() => { store = {} })
  }
})()

// Mock useSystemStore
const mockCheckActivationStatus = vi.fn()
vi.mock('@/stores/system', () => ({
  useSystemStore: () => ({
    activated: null,
    checkActivationStatus: mockCheckActivationStatus
  })
}))

// Mock useUserStore
const mockFetchUserInfo = vi.fn()
vi.mock('@/stores/user', () => ({
  useUserStore: () => ({
    getToken: () => localStorageMock.getItem('token'),
    fetchUserInfo: mockFetchUserInfo
  })
}))

// 模拟视图组件
vi.mock('@/views/ActivateView.vue', () => ({ default: { template: '<div>Activate</div>' } }))
vi.mock('@/views/LoginView.vue', () => ({ default: { template: '<div>Login</div>' } }))
vi.mock('@/views/BoardsView.vue', () => ({ default: { template: '<div>Boards</div>' } }))
vi.mock('@/views/BoardDetailView.vue', () => ({ default: { template: '<div>BoardDetail</div>' } }))
vi.mock('@/views/BoardKanbanView.vue', () => ({ default: { template: '<div>BoardKanban</div>' } }))
vi.mock('@/views/TeamsView.vue', () => ({ default: { template: '<div>Teams</div>' } }))
vi.mock('@/views/TeamDetailView.vue', () => ({ default: { template: '<div>TeamDetail</div>' } }))
vi.mock('@/views/UsersView.vue', () => ({ default: { template: '<div>Users</div>' } }))

describe('Router', () => {
  let router: Router

  beforeEach(() => {
    // 重置mocks
    vi.clearAllMocks()
    localStorageMock.clear()
    Object.defineProperty(window, 'localStorage', { value: localStorageMock, writable: true })
    
    // 设置Pinia
    setActivePinia(createPinia())
    
    // 默认系统已激活
    mockCheckActivationStatus.mockResolvedValue(true)
    
    // 重置模块缓存以获取新的路由实例
    vi.resetModules()
  })

  afterEach(() => {
    vi.clearAllMocks()
  })

  // 辅助函数：创建路由器并导航
  async function setupAndNavigate(path: string): Promise<Router> {
    const routerModule = await import('@/router/index')
    router = routerModule.default
    await router.push(path)
    await router.isReady()
    return router
  }

  describe('路由配置', () => {
    it('路由模块可以正确导入', async () => {
      const routerModule = await import('@/router/index')
      expect(routerModule.default).toBeDefined()
    })

    it('包含所有预期的路由', async () => {
      const routerModule = await import('@/router/index')
      const routes = routerModule.default.getRoutes()
      
      const routeNames = routes.map(r => r.name).filter(Boolean)
      expect(routeNames).toContain('Activate')
      expect(routeNames).toContain('Login')
      expect(routeNames).toContain('Boards')
      expect(routeNames).toContain('BoardDetail')
      expect(routeNames).toContain('BoardKanban')
      expect(routeNames).toContain('Teams')
      expect(routeNames).toContain('TeamDetail')
      expect(routeNames).toContain('Users')
    })

    it('根路径重定向到/boards', async () => {
      const routerModule = await import('@/router/index')
      const routes = routerModule.default.getRoutes()
      const rootRoute = routes.find(r => r.path === '/')
      expect(rootRoute?.redirect).toBe('/boards')
    })
  })

  describe('路由元信息', () => {
    it('登录页不需要认证', async () => {
      const routerModule = await import('@/router/index')
      const routes = routerModule.default.getRoutes()
      const loginRoute = routes.find(r => r.name === 'Login')
      expect(loginRoute?.meta?.requiresAuth).toBe(false)
    })

    it('激活页不需要认证', async () => {
      const routerModule = await import('@/router/index')
      const routes = routerModule.default.getRoutes()
      const activateRoute = routes.find(r => r.name === 'Activate')
      expect(activateRoute?.meta?.requiresAuth).toBe(false)
    })

    it('看板页需要认证', async () => {
      const routerModule = await import('@/router/index')
      const routes = routerModule.default.getRoutes()
      const boardsRoute = routes.find(r => r.name === 'Boards')
      expect(boardsRoute?.meta?.requiresAuth).toBe(true)
    })

    it('用户管理页需要管理员权限', async () => {
      const routerModule = await import('@/router/index')
      const routes = routerModule.default.getRoutes()
      const usersRoute = routes.find(r => r.name === 'Users')
      expect(usersRoute?.meta?.requiresAdmin).toBe(true)
    })

    it('各路由有正确的标题', async () => {
      const routerModule = await import('@/router/index')
      const routes = routerModule.default.getRoutes()
      
      expect(routes.find(r => r.name === 'Activate')?.meta?.title).toBe('系统激活')
      expect(routes.find(r => r.name === 'Login')?.meta?.title).toBe('登录')
      expect(routes.find(r => r.name === 'Boards')?.meta?.title).toBe('看板')
      expect(routes.find(r => r.name === 'Teams')?.meta?.title).toBe('我的团队')
      expect(routes.find(r => r.name === 'Users')?.meta?.title).toBe('用户管理')
    })
  })

  describe('导航守卫 - 系统未激活', () => {
    beforeEach(() => {
      mockCheckActivationStatus.mockResolvedValue(false)
    })

    it('系统未激活时访问任意页面跳转到激活页', async () => {
      localStorageMock.getItem.mockReturnValue('some-token')
      const router = await setupAndNavigate('/boards')
      expect(router.currentRoute.value.name).toBe('Activate')
    })

    it('系统未激活时可以访问激活页', async () => {
      const router = await setupAndNavigate('/activate')
      expect(router.currentRoute.value.name).toBe('Activate')
    })

    it('系统未激活时访问登录页跳转到激活页', async () => {
      const router = await setupAndNavigate('/login')
      expect(router.currentRoute.value.name).toBe('Activate')
    })

    it('系统未激活时访问团队页跳转到激活页', async () => {
      localStorageMock.getItem.mockReturnValue('some-token')
      const router = await setupAndNavigate('/teams')
      expect(router.currentRoute.value.name).toBe('Activate')
    })
  })

  describe('导航守卫 - 系统已激活，未登录', () => {
    beforeEach(() => {
      mockCheckActivationStatus.mockResolvedValue(true)
      localStorageMock.getItem.mockReturnValue(null)
    })

    it('未登录访问受保护页面跳转到登录页', async () => {
      const router = await setupAndNavigate('/boards')
      expect(router.currentRoute.value.name).toBe('Login')
    })

    it('未登录可以访问登录页', async () => {
      const router = await setupAndNavigate('/login')
      expect(router.currentRoute.value.name).toBe('Login')
    })

    it('未登录访问激活页跳转到登录页', async () => {
      const router = await setupAndNavigate('/activate')
      expect(router.currentRoute.value.name).toBe('Login')
    })

    it('未登录访问团队详情页跳转到登录页', async () => {
      const router = await setupAndNavigate('/teams/1')
      expect(router.currentRoute.value.name).toBe('Login')
    })

    it('未登录访问用户管理页跳转到登录页', async () => {
      const router = await setupAndNavigate('/users')
      expect(router.currentRoute.value.name).toBe('Login')
    })
  })

  describe('导航守卫 - 系统已激活，已登录', () => {
    beforeEach(() => {
      mockCheckActivationStatus.mockResolvedValue(true)
      localStorageMock.getItem.mockReturnValue('valid-token')
      // 默认返回管理员用户信息，用于访问用户管理页
      mockFetchUserInfo.mockResolvedValue({ id: 1, username: 'admin', role: 'admin' })
    })

    it('已登录可以访问看板页', async () => {
      const router = await setupAndNavigate('/boards')
      expect(router.currentRoute.value.name).toBe('Boards')
    })

    it('已登录访问登录页跳转到看板页', async () => {
      const router = await setupAndNavigate('/login')
      expect(router.currentRoute.value.name).toBe('Boards')
    })

    it('已登录访问激活页跳转到看板页', async () => {
      const router = await setupAndNavigate('/activate')
      expect(router.currentRoute.value.name).toBe('Boards')
    })

    it('已登录可以访问团队页', async () => {
      const router = await setupAndNavigate('/teams')
      expect(router.currentRoute.value.name).toBe('Teams')
    })

    it('已登录可以访问看板详情页', async () => {
      const router = await setupAndNavigate('/boards/1')
      expect(router.currentRoute.value.name).toBe('BoardDetail')
    })

    it('已登录可以访问看板Kanban页', async () => {
      const router = await setupAndNavigate('/boards/1/kanban')
      expect(router.currentRoute.value.name).toBe('BoardKanban')
    })

    it('已登录可以访问团队详情页', async () => {
      const router = await setupAndNavigate('/teams/1')
      expect(router.currentRoute.value.name).toBe('TeamDetail')
    })

    it('已登录可以访问用户管理页', async () => {
      const router = await setupAndNavigate('/users')
      expect(router.currentRoute.value.name).toBe('Users')
    })
  })

  describe('页面标题', () => {
    beforeEach(() => {
      mockCheckActivationStatus.mockResolvedValue(true)
      localStorageMock.getItem.mockReturnValue('valid-token')
      // 默认返回管理员用户信息，用于访问用户管理页
      mockFetchUserInfo.mockResolvedValue({ id: 1, username: 'admin', role: 'admin' })
    })

    it('导航到看板页设置正确标题', async () => {
      await setupAndNavigate('/boards')
      expect(document.title).toBe('看板 - Kanban')
    })

    it('导航到登录页设置正确标题', async () => {
      localStorageMock.getItem.mockReturnValue(null)
      await setupAndNavigate('/login')
      expect(document.title).toBe('登录 - Kanban')
    })

    it('导航到团队页设置正确标题', async () => {
      await setupAndNavigate('/teams')
      expect(document.title).toBe('我的团队 - Kanban')
    })

    it('导航到用户管理页设置正确标题', async () => {
      await setupAndNavigate('/users')
      expect(document.title).toBe('用户管理 - Kanban')
    })
  })

  describe('路由参数', () => {
    beforeEach(() => {
      mockCheckActivationStatus.mockResolvedValue(true)
      localStorageMock.getItem.mockReturnValue('valid-token')
    })

    it('看板详情页正确接收id参数', async () => {
      const router = await setupAndNavigate('/boards/123')
      expect(router.currentRoute.value.params.id).toBe('123')
    })

    it('团队详情页正确接收id参数', async () => {
      const router = await setupAndNavigate('/teams/456')
      expect(router.currentRoute.value.params.id).toBe('456')
    })

    it('看板Kanban页正确接收id参数', async () => {
      const router = await setupAndNavigate('/boards/789/kanban')
      expect(router.currentRoute.value.params.id).toBe('789')
    })
  })
})
