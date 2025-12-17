/**
 * BoardDetailView视图测试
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
  NCard: { template: '<div><slot /><slot name="header" /></div>' },
  NSpin: { template: '<div class="n-spin"><slot /></div>', props: ['show'] },
  NModal: { template: '<div v-if="show"><slot /><slot name="action" /></div>', props: ['show'] },
  NForm: { template: '<form><slot /></form>' },
  NFormItem: { template: '<div><slot /></div>' },
  NInput: { template: '<input />' },
  NSpace: { template: '<div><slot /></div>' },
  NText: { template: '<span><slot /></span>' },
  NDescriptions: { template: '<div><slot /></div>' },
  NDescriptionsItem: { template: '<div><slot /></div>' },
  NPopconfirm: { template: '<div><slot /><slot name="action" /></div>' },
  NEmpty: { template: '<div class="n-empty"><slot /></div>' },
  NTable: { template: '<table><slot /></table>' },
  useMessage: () => messageMocks,
  useDialog: () => ({
    warning: (opts: any) => opts?.onPositiveClick?.()
  })
}))

// Mock vue-router
const mockPush = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: mockPush,
    back: vi.fn()
  }),
  useRoute: () => ({
    params: { id: '1' }
  })
}))

const boardStoreMock = {
  currentBoard: {
    id: 1,
    name: '测试看板',
    description: '描述',
    team_id: 1,
    creator: { id: 1, display_name: '创建者' },
    created_at: '2024-01-01T00:00:00Z'
  },
  currentLists: [{ id: 10, name: '待办', position: 0 }],
  boardDetailLoading: false,
  listsLoading: false,
  fetchBoardDetail: vi.fn().mockResolvedValue({}),
  fetchLists: vi.fn().mockResolvedValue([]),
  editBoard: vi.fn().mockResolvedValue({}),
  removeBoard: vi.fn().mockResolvedValue({}),
  addList: vi.fn().mockResolvedValue({ id: 11, name: '新列表', position: 1 }),
  editList: vi.fn().mockResolvedValue({}),
  removeList: vi.fn().mockResolvedValue({}),
  reorderLists: vi.fn().mockResolvedValue({}),
  clearCurrentBoard: vi.fn()
}

const teamStoreMock = {
  currentTeam: { id: 1, name: '测试团队' },
  members: [],
  currentMembers: [
    { id: 1, user_id: 1, role: 'admin', user: { id: 1 } }
  ],
  fetchMembers: vi.fn().mockResolvedValue([]),
  fetchTeam: vi.fn().mockResolvedValue({})
}

const userStoreMock = {
  userInfo: { id: 1, username: 'admin' }
}

// Mock stores
vi.mock('@/stores/board', () => ({
  useBoardStore: vi.fn(() => boardStoreMock)
}))

vi.mock('@/stores/team', () => ({
  useTeamStore: vi.fn(() => teamStoreMock)
}))

vi.mock('@/stores/user', () => ({
  useUserStore: vi.fn(() => userStoreMock)
}))

import BoardDetailView from '@/views/BoardDetailView.vue'

describe('BoardDetailView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockPush.mockReset()
    boardStoreMock.currentBoard = {
      id: 1,
      name: '测试看板',
      description: '描述',
      team_id: 1,
      creator: { id: 1, display_name: '创建者' },
      created_at: '2024-01-01T00:00:00Z'
    }
    boardStoreMock.currentLists = [{ id: 10, name: '待办', position: 0 }]
  })

  it('渲染看板详情并加载数据', async () => {
    const wrapper = mount(BoardDetailView)
    await flushPromises()

    expect(boardStoreMock.fetchBoardDetail).toHaveBeenCalledWith(1)
    expect(boardStoreMock.fetchLists).toHaveBeenCalledWith(1)
    expect(teamStoreMock.fetchMembers).toHaveBeenCalledWith(1)
    expect(wrapper.find('.detail-container').exists()).toBe(true)
    expect(wrapper.text()).toContain('测试看板')
  })

  it('编辑、创建列表、保存列表、移动排序', async () => {
    boardStoreMock.currentLists = [
      { id: 10, name: '待办', position: 0 },
      { id: 11, name: '进行中', position: 1 }
    ]
    const wrapper = mount(BoardDetailView)
    await flushPromises()

    // 编辑保存
    ;(wrapper.vm as any).editForm.name = '新看板'
    await (wrapper.vm as any).handleSaveEdit()
    expect(boardStoreMock.editBoard).toHaveBeenCalledWith(1, expect.objectContaining({ name: '新看板' }))

    // 创建列表
    ;(wrapper.vm as any).createListForm.name = '新列表'
    await (wrapper.vm as any).handleCreateList()
    expect(boardStoreMock.addList).toHaveBeenCalledWith(1, { name: '新列表' })

    // 编辑列表保存
    ;(wrapper.vm as any).openEditListModal({ id: 10, name: '待办' })
    ;(wrapper.vm as any).editListForm.name = '已完成'
    await (wrapper.vm as any).handleSaveList()
    expect(boardStoreMock.editList).toHaveBeenCalledWith(1, 10, { name: '已完成' })

    // 排序移动
    await (wrapper.vm as any).moveList({ id: 10, position: 0 } as any, 'down')
    expect(boardStoreMock.reorderLists).toHaveBeenCalled()

    // 删除看板（自动确认）
    await (wrapper.vm as any).handleDeleteBoard()
    expect(boardStoreMock.removeBoard).toHaveBeenCalledWith(1)
  })

  it('处理异常与列表操作分支', async () => {
    boardStoreMock.fetchBoardDetail.mockRejectedValueOnce({ response: { status: 404 } })
    const errorWrapper = mount(BoardDetailView)
    await flushPromises()
    expect(messageMocks.error).toHaveBeenCalled()
    expect(mockPush).toHaveBeenCalledWith('/boards')

    const wrapper = mount(BoardDetailView)
    await flushPromises()

    // 创建列表弹窗及校验
    ;(wrapper.vm as any).openCreateListModal()
    expect((wrapper.vm as any).showCreateListModal).toBe(true)
    await (wrapper.vm as any).handleCreateList()
    expect(messageMocks.warning).toHaveBeenCalled()
    ;(wrapper.vm as any).createListForm.name = '新增列表'
    await (wrapper.vm as any).handleCreateList()
    expect(boardStoreMock.addList).toHaveBeenCalledWith(1, { name: '新增列表' })

    // 编辑看板名称为空
    ;(wrapper.vm as any).editForm.name = ''
    await (wrapper.vm as any).handleSaveEdit()
    expect(messageMocks.warning).toHaveBeenCalled()

    // 删除列表
    await (wrapper.vm as any).handleDeleteList({ id: 10, name: '待办' } as any)
    expect(boardStoreMock.removeList).toHaveBeenCalledWith(1, 10)

    // 列表排序
    boardStoreMock.currentLists = [
      { id: 10, name: '待办', position: 0 },
      { id: 11, name: '进行中', position: 1 }
    ]
    await (wrapper.vm as any).moveList(boardStoreMock.currentLists[0] as any, 'down')
    expect(boardStoreMock.reorderLists).toHaveBeenCalled()

    // 返回按钮
    ;(wrapper.vm as any).goBack()
    expect(mockPush).toHaveBeenCalledWith('/boards')
  })
})
