/**
 * BoardsView视图测试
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
  NSelect: { template: '<select />' },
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

const boardStoreMock = {
  boards: [],
  boardsLoading: false,
  fetchBoards: vi.fn().mockResolvedValue([]),
  addBoard: vi.fn().mockResolvedValue({})
}

const teamStoreMock = {
  teams: [],
  fetchTeams: vi.fn().mockResolvedValue([])
}

// Mock stores
vi.mock('@/stores/board', () => ({
  useBoardStore: vi.fn(() => boardStoreMock)
}))

vi.mock('@/stores/team', () => ({
  useTeamStore: vi.fn(() => teamStoreMock)
}))

import BoardsView from '@/views/BoardsView.vue'

describe('BoardsView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    boardStoreMock.boards = []
    boardStoreMock.boardsLoading = false
    boardStoreMock.fetchBoards.mockResolvedValue([])
    boardStoreMock.addBoard.mockResolvedValue({})
    teamStoreMock.teams = []
    teamStoreMock.fetchTeams.mockResolvedValue([])
    mockPush.mockReset()
    messageMocks.warning.mockClear()
    messageMocks.success.mockClear()
    messageMocks.error.mockClear()
  })

  it('渲染看板视图', () => {
    const wrapper = mount(BoardsView)
    expect(wrapper.exists()).toBe(true)
  })

  it('空boards时可以打开创建模态框', () => {
    const wrapper = mount(BoardsView)
    wrapper.vm.openCreateModal()
    expect(wrapper.vm.showCreateModal).toBe(true)
  })

  it('创建表单初始化', () => {
    const wrapper = mount(BoardsView)
    wrapper.vm.openCreateModal()
    expect(wrapper.vm.createForm).toEqual({ name: '', description: '', team_id: null })
  })

  it('点击看板跳转到看板详情', async () => {
    boardStoreMock.boards = [{
      id: 1,
      name: '测试看板',
      description: '描述',
      team_id: 1,
      creator: { display_name: '创建者' }
    } as any]
    teamStoreMock.teams = [{ id: 1, name: '测试团队' }] as any

    const wrapper = mount(BoardsView)
    await flushPromises()

    wrapper.vm.goToBoard(1)
    expect(mockPush).toHaveBeenCalledWith('/boards/1/kanban')
  })

  it('获取团队名称', () => {
    teamStoreMock.teams = [{ id: 1, name: '测试团队' }] as any
    
    const wrapper = mount(BoardsView)
    
    expect(wrapper.vm.getTeamName(1)).toBe('测试团队')
    expect(wrapper.vm.getTeamName(999)).toBe('未知团队')
  })

  it('加载失败及创建看板分支', async () => {
    boardStoreMock.fetchBoards.mockRejectedValueOnce(new Error('load error'))
    const errorWrapper = mount(BoardsView)
    await flushPromises()
    expect(messageMocks.error).toHaveBeenCalled()

    const wrapper = mount(BoardsView)
    await flushPromises()
    wrapper.vm.openCreateModal()
    await (wrapper.vm as any).handleCreate()
    expect(messageMocks.warning).toHaveBeenCalledWith('请输入看板名称')

    ;(wrapper.vm as any).createForm.name = '新看板'
    await (wrapper.vm as any).handleCreate()
    expect(messageMocks.warning).toHaveBeenCalledWith('请选择所属团队')

    ;(wrapper.vm as any).createForm.team_id = 1
    await (wrapper.vm as any).handleCreate()
    expect(boardStoreMock.addBoard).toHaveBeenCalledWith(expect.objectContaining({ name: '新看板', team_id: 1 }))
    expect(messageMocks.success).toHaveBeenCalled()

    boardStoreMock.addBoard.mockRejectedValueOnce(new Error('fail'))
    ;(wrapper.vm as any).createForm.name = '失败看板'
    await (wrapper.vm as any).handleCreate()
    expect(messageMocks.error).toHaveBeenCalled()
  })
})
