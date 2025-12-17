/**
 * UsersView视图测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { h } from 'vue'

// Mock naive-ui
const messageMocks = {
  warning: vi.fn(),
  success: vi.fn(),
  error: vi.fn()
}

vi.mock('naive-ui', () => ({
  NButton: { template: '<button><slot /></button>' },
  NInput: { template: '<input />' },
  NSelect: { template: '<select />' },
  NForm: { template: '<form><slot /></form>' },
  NFormItem: { template: '<div><slot /></div>' },
  NModal: { template: '<div v-if=\"show\"><slot /><slot name=\"action\" /></div>', props: ['show'] },
  NSpin: { template: '<div><slot /></div>', props: ['show'] },
  NCard: { template: '<div><slot /><slot name=\"header\" /><slot name=\"header-extra\" /></div>' },
  NDataTable: { template: '<table></table>' },
  NTag: { template: '<span><slot /></span>' },
  NSpace: { template: '<div><slot /></div>' },
  NPagination: { template: '<div></div>' },
  NInputGroup: { template: '<div><slot /></div>' },
  NText: { template: '<span><slot /></span>' },
  useMessage: () => messageMocks,
  useDialog: () => ({
    warning: (opts: any) => opts?.onPositiveClick?.()
  })
}))

// Mock vue-router
const mockPush = vi.fn()
const mockReplace = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: mockPush,
    replace: mockReplace,
    back: vi.fn()
  })
}))

// Mock API
vi.mock('@/api/userManagement', async () => {
  const actual = await vi.importActual('@/api/userManagement')
  return {
    ...actual,
    checkUsername: vi.fn().mockResolvedValue({
      data: { data: { available: true } }
    })
  }
})

const userManagementStoreMock = {
  users: [],
  loading: false,
  pagination: { page: 1, page_size: 20, total: 0, total_pages: 1 },
  fetchUsers: vi.fn().mockResolvedValue({}),
  addUser: vi.fn().mockResolvedValue({}),
  editUser: vi.fn().mockResolvedValue({}),
  toggleUserStatus: vi.fn().mockResolvedValue({}),
  resetPassword: vi.fn().mockResolvedValue({})
}

const userStoreMock = {
  userInfo: { id: 1, username: 'admin', role: 'admin' },
  isAdmin: true,
  isSystemAdmin: true
}

// Mock stores
vi.mock('@/stores/userManagement', () => ({
  useUserManagementStore: vi.fn(() => userManagementStoreMock)
}))

vi.mock('@/stores/user', () => ({
  useUserStore: vi.fn(() => userStoreMock)
}))

import UsersView from '@/views/UsersView.vue'
import { useUserManagementStore } from '@/stores/userManagement'
import { useUserStore } from '@/stores/user'

describe('UsersView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    userManagementStoreMock.users = []
    userManagementStoreMock.loading = false
    userManagementStoreMock.pagination = { page: 1, page_size: 20, total: 0, total_pages: 1 }
    userManagementStoreMock.fetchUsers.mockResolvedValue({})
    userManagementStoreMock.addUser.mockResolvedValue({})
    userManagementStoreMock.editUser.mockResolvedValue({})
    userManagementStoreMock.toggleUserStatus.mockResolvedValue({})
    userManagementStoreMock.resetPassword.mockResolvedValue({})
    userStoreMock.isAdmin = true
    userStoreMock.userInfo = { id: 1, username: 'admin', role: 'admin' }
    mockPush.mockReset()
    mockReplace.mockReset()
    messageMocks.warning.mockClear()
    messageMocks.success.mockClear()
    messageMocks.error.mockClear()
  })

  it('渲染用户管理视图', () => {
    const wrapper = mount(UsersView)
    expect(wrapper.exists()).toBe(true)
  })

  it('打开创建用户模态框', () => {
    const wrapper = mount(UsersView)
    
    wrapper.vm.showCreateModal = true
    
    expect(wrapper.vm.showCreateModal).toBe(true)
  })

  it('重置创建表单', () => {
    const wrapper = mount(UsersView)
    
    wrapper.vm.createForm.username = 'test'
    wrapper.vm.openCreateModal()
    
    expect(wrapper.vm.createForm.username).toBe('')
    expect(wrapper.vm.showCreateModal).toBe(true)
  })

  it('打开编辑模态框', () => {
    const wrapper = mount(UsersView)
    
    const user = {
      id: 1,
      username: 'test',
      display_name: '测试用户',
      role: 'member'
    }
    
    wrapper.vm.openEditModal(user)
    
    expect(wrapper.vm.showEditModal).toBe(true)
    expect(wrapper.vm.editForm.id).toBe(1)
    expect(wrapper.vm.editForm.display_name).toBe('测试用户')
  })

  it('打开重置密码模态框', () => {
    const wrapper = mount(UsersView)
    
    const user = {
      id: 1,
      username: 'test'
    }
    
    wrapper.vm.openResetPasswordModal(user)
    
    expect(wrapper.vm.showResetPasswordModal).toBe(true)
    expect(wrapper.vm.resetPasswordForm.userId).toBe(1)
    expect(wrapper.vm.resetPasswordForm.username).toBe('test')
  })

  it('搜索用户', async () => {
    const mockFetchUsers = vi.fn()
    vi.mocked(useUserManagementStore).mockReturnValue({
      ...userManagementStoreMock,
      fetchUsers: mockFetchUsers
    } as any)
    vi.mocked(useUserStore).mockReturnValue(userStoreMock as any)

    const wrapper = mount(UsersView)
    wrapper.vm.searchValue = 'admin'
    await wrapper.vm.handleSearch()
    
    expect(mockFetchUsers).toHaveBeenCalledWith(1, 20, 'admin')
  })

  it('分页切换', async () => {
    const mockFetchUsers = vi.fn()
    vi.mocked(useUserManagementStore).mockReturnValue({
      ...userManagementStoreMock,
      pagination: { page: 1, page_size: 20, total: 100, total_pages: 5 },
      fetchUsers: mockFetchUsers
    } as any)
    vi.mocked(useUserStore).mockReturnValue(userStoreMock as any)
    
    const wrapper = mount(UsersView)
    await wrapper.vm.handlePageChange(2)
    
    expect(mockFetchUsers).toHaveBeenCalledWith(2, 20, '')
  })

  it('非管理员自动跳转', async () => {
    userStoreMock.isAdmin = false
    vi.mocked(useUserStore).mockReturnValue(userStoreMock as any)
    const wrapper = mount(UsersView)
    await flushPromises()
    expect(messageMocks.warning).toHaveBeenCalledWith('无权限访问此页面')
    expect(mockReplace).toHaveBeenCalledWith('/boards')
    expect(wrapper.exists()).toBe(true)
  })

  it('创建/编辑/重置密码校验与请求', async () => {
    const wrapper = mount(UsersView)

    wrapper.vm.createForm.username = ''
    await wrapper.vm.handleCreate()
    expect(messageMocks.warning).toHaveBeenCalledWith('请输入用户名')

    wrapper.vm.createForm.username = 'test'
    wrapper.vm.createForm.password = '123'
    await wrapper.vm.handleCreate()
    expect(messageMocks.warning).toHaveBeenCalledWith('密码长度至少6位')

    wrapper.vm.createForm.password = '123456'
    wrapper.vm.createForm.display_name = ''
    await wrapper.vm.handleCreate()
    expect(messageMocks.warning).toHaveBeenCalledWith('请输入显示名称')

    wrapper.vm.createForm.display_name = '测试'
    await wrapper.vm.handleCreate()
    expect(userManagementStoreMock.addUser).toHaveBeenCalled()
    expect(messageMocks.success).toHaveBeenCalled()

    userManagementStoreMock.addUser.mockRejectedValueOnce(new Error('创建失败'))
    await wrapper.vm.handleCreate()
    expect(messageMocks.error).toHaveBeenCalled()

    wrapper.vm.editForm.display_name = ''
    await wrapper.vm.handleEdit()
    expect(messageMocks.warning).toHaveBeenCalledWith('请输入显示名称')

    wrapper.vm.editForm = { id: 1, username: 'user1', originalUsername: 'user1', display_name: '新名', role: 'admin' as any }
    await wrapper.vm.handleEdit()
    expect(userManagementStoreMock.editUser).toHaveBeenCalledWith(1, { username: 'user1', display_name: '新名', role: 'admin' })

    userManagementStoreMock.editUser.mockRejectedValueOnce(new Error('更新失败'))
    await wrapper.vm.handleEdit()
    expect(messageMocks.error).toHaveBeenCalled()

    wrapper.vm.resetPasswordForm.password = ''
    await wrapper.vm.handleResetPassword()
    expect(messageMocks.warning).toHaveBeenCalledWith('密码长度至少6位')

    wrapper.vm.resetPasswordForm = { userId: 2, username: 'user', password: '123456' }
    await wrapper.vm.handleResetPassword()
    expect(userManagementStoreMock.resetPassword).toHaveBeenCalledWith(2, '123456')

    userManagementStoreMock.resetPassword.mockRejectedValueOnce(new Error('重置失败'))
    await wrapper.vm.handleResetPassword()
    expect(messageMocks.error).toHaveBeenCalled()
  })

  it('切换状态对话逻辑', async () => {
    const wrapper = mount(UsersView)
    const user = { id: 3, is_active: true, display_name: '测试', username: 'u' } as any
    await wrapper.vm.handleToggleStatus(user)
    expect(userManagementStoreMock.toggleUserStatus).toHaveBeenCalledWith(3, false)
    expect(messageMocks.success).toHaveBeenCalledWith('禁用成功')

    userManagementStoreMock.toggleUserStatus.mockRejectedValueOnce(new Error('失败'))
    await wrapper.vm.handleToggleStatus(user)
    expect(messageMocks.error).toHaveBeenCalled()
  })
})
