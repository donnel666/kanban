/**
 * TeamsView视图测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

// Mock naive-ui
const messageMocks = {
  warning: vi.fn(),
  success: vi.fn(),
  error: vi.fn()
}

vi.mock('naive-ui', () => ({
  NButton: { template: '<button><slot /></button>' },
  NInput: { template: '<input />' },
  NForm: { template: '<form><slot /></form>' },
  NFormItem: { template: '<div><slot /></div>' },
  NModal: { template: '<div v-if="show"><slot /><slot name="action" /></div>', props: ['show'] },
  NSpin: { template: '<div><slot /></div>', props: ['show'] },
  NCard: { template: '<div><slot /><slot name="header" /><slot name="footer" /></div>' },
  NEmpty: { template: '<div><slot /><slot name="extra" /></div>' },
  NIcon: { template: '<span><slot /></span>' },
  useMessage: () => messageMocks
}))

// Mock vue-router
const mockPush = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: mockPush
  })
}))

const teamStoreMock = {
  teams: [],
  teamsLoading: false,
  fetchTeams: vi.fn().mockResolvedValue([]),
  addTeam: vi.fn().mockResolvedValue({})
}

// Mock stores
vi.mock('@/stores/team', () => ({
  useTeamStore: vi.fn(() => teamStoreMock)
}))

import TeamsView from '@/views/TeamsView.vue'

describe('TeamsView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    teamStoreMock.teams = []
    teamStoreMock.teamsLoading = false
    teamStoreMock.fetchTeams.mockResolvedValue([])
    teamStoreMock.addTeam.mockResolvedValue({})
    mockPush.mockReset()
    messageMocks.warning.mockClear()
    messageMocks.success.mockClear()
    messageMocks.error.mockClear()
  })

  it('渲染团队视图', () => {
    const wrapper = mount(TeamsView)
    expect(wrapper.exists()).toBe(true)
  })

  it('空teams时可以打开创建模态框', () => {
    const wrapper = mount(TeamsView)
    wrapper.vm.openCreateModal()
    expect(wrapper.vm.showCreateModal).toBe(true)
  })

  it('创建表单初始化', () => {
    const wrapper = mount(TeamsView)
    wrapper.vm.openCreateModal()
    expect(wrapper.vm.createForm).toEqual({ name: '', description: '' })
  })

  it('点击团队跳转到团队详情', () => {
    teamStoreMock.teams = [{
      id: 1,
      name: '测试团队',
      description: '描述',
      creator: { display_name: '创建者' }
    }] as any

    const wrapper = mount(TeamsView)
    
    wrapper.vm.goToTeam(1)
    expect(mockPush).toHaveBeenCalledWith('/teams/1')
  })

  it('打开创建模态框', () => {
    const wrapper = mount(TeamsView)
    
    wrapper.vm.openCreateModal()
    
    expect(wrapper.vm.showCreateModal).toBe(true)
    expect(wrapper.vm.createForm).toEqual({ name: '', description: '' })
  })

  it('表单验证 - 空团队名称', async () => {
    const wrapper = mount(TeamsView)
    wrapper.vm.showCreateModal = true
    wrapper.vm.createForm.name = ''
    
    await wrapper.vm.handleCreate()
    
    // 不应该调用addTeam（因为验证失败）
    expect(teamStoreMock.addTeam).not.toHaveBeenCalled()
  })

  it('成功创建团队', async () => {
    const wrapper = mount(TeamsView)
    wrapper.vm.showCreateModal = true
    wrapper.vm.createForm.name = '新团队'
    wrapper.vm.createForm.description = '团队描述'
    
    await wrapper.vm.handleCreate()
    await flushPromises()
    
    expect(teamStoreMock.addTeam).toHaveBeenCalledWith({
      name: '新团队',
      description: '团队描述'
    })
  })

  it('加载失败与创建失败提示', async () => {
    teamStoreMock.fetchTeams.mockRejectedValueOnce(new Error('load error'))
    const errorWrapper = mount(TeamsView)
    await flushPromises()
    expect(messageMocks.error).toHaveBeenCalled()

    const wrapper = mount(TeamsView)
    wrapper.vm.showCreateModal = true
    wrapper.vm.createForm.name = '测试团队'
    wrapper.vm.createForm.description = ''
    await wrapper.vm.handleCreate()
    expect(teamStoreMock.addTeam).toHaveBeenCalled()
    expect(messageMocks.success).toHaveBeenCalled()

    teamStoreMock.addTeam.mockRejectedValueOnce(new Error('fail'))
    await wrapper.vm.handleCreate()
    expect(messageMocks.error).toHaveBeenCalled()
  })
})
