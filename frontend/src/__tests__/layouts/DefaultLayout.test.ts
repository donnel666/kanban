/**
 * DefaultLayout布局测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

// Mock naive-ui
vi.mock('naive-ui', () => ({
  NLayout: { template: '<div><slot /></div>' },
  NLayoutSider: { template: '<div><slot /></div>' },
  NLayoutContent: { template: '<div><slot /></div>' },
  NLayoutHeader: { template: '<header><slot /></header>' },
  NDivider: { template: '<div></div>' },
  NMenu: { template: '<nav></nav>' },
  NSpace: { template: '<div><slot /></div>' },
  NButton: { template: '<button><slot /></button>' },
  NIcon: { template: '<span><slot /></span>' },
  NAvatar: { template: '<div></div>' },
  NDropdown: { template: '<div><slot /></div>' },
  NBreadcrumb: { template: '<nav><slot /></nav>' },
  NBreadcrumbItem: { template: '<span><slot /></span>' },
  NText: { template: '<span><slot /></span>' },
  useMessage: () => ({
    success: vi.fn(),
    error: vi.fn()
  })
}))

// Mock vue-router
const mockPush = vi.fn()
const routeMock = vi.hoisted(() => ({ path: '/boards', fullPath: '/boards', meta: { title: '看板' } }))
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: mockPush
  }),
  useRoute: () => routeMock,
  RouterView: { template: '<div></div>' },
  RouterLink: { template: '<a><slot /></a>' }
}))

const userStoreMock = vi.hoisted(() => ({
  userInfo: { id: 1, username: 'admin', displayName: '管理员', role: 'admin', avatarUrl: null },
  isAdmin: true,
  logout: vi.fn(),
  getToken: vi.fn().mockReturnValue('test-token'),
  setUserInfo: vi.fn(),
  fetchUserInfo: vi.fn().mockResolvedValue({ id: 1, username: 'admin', display_name: '管理员', role: 'admin', is_active: true, avatar_url: null })
}))

vi.mock('@/stores/user', () => ({
  useUserStore: vi.fn(() => userStoreMock)
}))

vi.mock('@/stores/app', () => ({
  useAppStore: vi.fn(() => ({
    collapsed: false,
    toggleCollapsed: vi.fn()
  }))
}))

const getCurrentUserMock = vi.hoisted(() => vi.fn().mockResolvedValue({
  data: { data: { id: 1, username: 'admin', display_name: '管理员', role: 'admin', is_active: true, avatar_url: null } }
}))

vi.mock('@/api/auth', () => ({
  getCurrentUser: getCurrentUserMock
}))

import DefaultLayout from '@/layouts/DefaultLayout.vue'

describe('DefaultLayout', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    routeMock.path = '/boards'
    routeMock.fullPath = '/boards'
    userStoreMock.isAdmin = true
    userStoreMock.userInfo = null as any
    userStoreMock.getToken.mockReturnValue('test-token')
    // 重置 fetchUserInfo mock 返回用户信息
    userStoreMock.fetchUserInfo.mockResolvedValue({ id: 1, username: 'admin', display_name: '管理员', role: 'admin', is_active: true, avatar_url: null })
    mockPush.mockReset()
  })

  it('初始化用户信息成功与失败', async () => {
    const wrapper = mount(DefaultLayout)
    await flushPromises()
    // 组件使用 userStore.fetchUserInfo 而不是直接调用 getCurrentUser API
    expect(userStoreMock.fetchUserInfo).toHaveBeenCalled()

    // 测试获取用户信息失败的情况
    userStoreMock.fetchUserInfo.mockResolvedValueOnce(null)
    const wrapper2 = mount(DefaultLayout)
    await flushPromises()
    expect(userStoreMock.logout).toHaveBeenCalled()
    expect(mockPush).toHaveBeenCalledWith('/login')
    expect(wrapper2.exists()).toBe(true)
  })

  it('菜单点击跳转', () => {
    const wrapper = mount(DefaultLayout)
    ;(wrapper.vm as any).handleMenuSelect('boards')
    ;(wrapper.vm as any).handleMenuSelect('teams')
    ;(wrapper.vm as any).handleMenuSelect('users')
    expect(mockPush).toHaveBeenCalledWith('/boards')
    expect(mockPush).toHaveBeenCalledWith('/teams')
    expect(mockPush).toHaveBeenCalledWith('/users')
  })

  it('用户菜单退出登录', () => {
    const wrapper = mount(DefaultLayout)
    ;(wrapper.vm as any).handleUserMenuSelect('logout')
    expect(userStoreMock.logout).toHaveBeenCalled()
    expect(mockPush).toHaveBeenCalledWith('/login')
  })

  it('管理员展示用户管理菜单', () => {
    const wrapper = mount(DefaultLayout)
    expect((wrapper.vm as any).menuOptions.some((o: any) => o.key === 'users')).toBe(true)
    userStoreMock.isAdmin = false
    const wrapper2 = mount(DefaultLayout)
    expect((wrapper2.vm as any).menuOptions.some((o: any) => o.key === 'users')).toBe(false)
  })

  it('看板视图去除padding', async () => {
    routeMock.path = '/boards/1/kanban'
    routeMock.fullPath = '/boards/1/kanban'
    const wrapper = mount(DefaultLayout, { slots: { default: '<div class="slot-content"></div>' } })
    await flushPromises()
    expect(wrapper.find('.content-wrapper').classes()).toContain('no-padding')
  })
})
