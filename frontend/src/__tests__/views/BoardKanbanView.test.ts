/**
 * BoardKanbanView视图测试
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
  NIcon: { template: '<span><slot /></span>' },
  NSpin: { template: '<div class="n-spin"><slot /></div>', props: ['show'] },
  NModal: { template: '<div v-if="show"><slot /></div>', props: ['show'] },
  NEmpty: { template: '<div class="n-empty"><slot /></div>' },
  NSpace: { template: '<div><slot /></div>' },
  NDropdown: { template: '<div><slot /></div>' },
  NInput: { template: '<input />' },
  NForm: { template: '<form><slot /></form>' },
  NFormItem: { template: '<div><slot /></div>' },
  useMessage: () => messageMocks,
  // 直接执行确认回调，覆盖删除等分支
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
  currentBoard: { id: 1, name: '测试看板', description: '描述', team_id: 1 },
  currentLists: [{ id: 10, name: '待办', position: 0 }],
  boardDetailLoading: false,
  fetchBoardDetail: vi.fn().mockResolvedValue({}),
  fetchLists: vi.fn().mockResolvedValue([]),
  editBoard: vi.fn().mockResolvedValue({}),
  removeBoard: vi.fn().mockResolvedValue({}),
  addList: vi.fn().mockResolvedValue({ id: 99, name: '新列表', position: 1 }),
  editList: vi.fn().mockResolvedValue({}),
  removeList: vi.fn().mockResolvedValue({}),
  reorderLists: vi.fn().mockResolvedValue([]),
  clearCurrentBoard: vi.fn(),
  updateListLocal: vi.fn()
}

const taskStoreMock = {
  tasksByList: { 10: [] },
  tasks: [],
  currentTask: null as any,
  fetchTasks: vi.fn().mockResolvedValue([]),
  addTask: vi.fn().mockResolvedValue({ id: 1, title: '任务', list_id: 10, items: [] }),
  addTaskItem: vi.fn().mockResolvedValue({}),
  editTaskItem: vi.fn().mockResolvedValue({}),
  batchEditTaskItems: vi.fn().mockResolvedValue({}),
  addComment: vi.fn().mockResolvedValue({}),
  editTask: vi.fn().mockResolvedValue({}),
  moveTaskLocal: vi.fn(),
  reorderTaskList: vi.fn().mockResolvedValue({}),
  clearAll: vi.fn(),
  clearCurrentTask: vi.fn()
}

const teamStoreMock = {
  currentMembers: [
    { user_id: 1, role: 'admin', user: { id: 1, display_name: '用户1' } },
    { user_id: 2, role: 'member', user: { id: 2, display_name: '用户2' } }
  ],
  fetchMembers: vi.fn().mockResolvedValue([])
}

const userStoreMock = {
  userInfo: { id: 1, username: 'admin' }
}

// Mock stores
vi.mock('@/stores/board', () => ({
  useBoardStore: vi.fn(() => boardStoreMock)
}))

vi.mock('@/stores/task', () => ({
  useTaskStore: vi.fn(() => taskStoreMock)
}))

vi.mock('@/stores/team', () => ({
  useTeamStore: vi.fn(() => teamStoreMock)
}))

vi.mock('@/stores/user', () => ({
  useUserStore: vi.fn(() => userStoreMock)
}))

// Mock vuedraggable
vi.mock('vuedraggable', () => ({
  default: { template: '<div class="draggable"><slot /></div>' }
}))

// Mock组件
vi.mock('@/components/BoardColumn.vue', () => ({
  default: { template: '<div class="board-column"></div>' }
}))

vi.mock('@/components/AddTaskModal.vue', () => ({
  default: { template: '<div class="add-task-modal"></div>' }
}))

vi.mock('@/components/TaskDetailModal.vue', () => ({
  default: { template: '<div class="task-detail-modal"></div>' }
}))

// Mock permission store
const permissionStoreMock = {
  canManageBoard: vi.fn().mockReturnValue(true),
  canManageTeam: vi.fn().mockReturnValue(false),
  isSystemAdmin: false,
  loaded: true,
  fetchPermissions: vi.fn().mockResolvedValue({})
}

vi.mock('@/stores/permission', () => ({
  usePermissionStore: vi.fn(() => permissionStoreMock)
}))

// Mock usePasswordConfirm composable
const mockConfirmWithPassword = vi.fn()
vi.mock('@/composables', () => ({
  usePasswordConfirm: () => ({
    confirmWithPassword: mockConfirmWithPassword
  })
}))

// Mock login API for delete board tests
vi.mock('@/api/auth', () => ({
  login: vi.fn()
}))

import BoardKanbanView from '@/views/BoardKanbanView.vue'

describe('BoardKanbanView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockPush.mockReset()
    mockConfirmWithPassword.mockClear()
    boardStoreMock.currentBoard = { id: 1, name: '测试看板', description: '描述', team_id: 1 }
    boardStoreMock.currentLists = [{ id: 10, name: '待办', position: 0 }]
    taskStoreMock.tasksByList = { 10: [] }
    taskStoreMock.tasks = []
  })

  it('渲染看板并加载数据', async () => {
    const wrapper = mount(BoardKanbanView)
    await flushPromises()

    expect(boardStoreMock.fetchBoardDetail).toHaveBeenCalledWith(1)
    expect(taskStoreMock.fetchTasks).toHaveBeenCalledWith(1)
    expect(teamStoreMock.fetchMembers).toHaveBeenCalledWith(1)
    expect(wrapper.find('.kanban-container').exists()).toBe(true)
    expect(wrapper.text()).toContain('测试看板')
  })

  it('编辑保存、创建泳道、添加任务、拖拽排序、延期操作', async () => {
    const wrapper = mount(BoardKanbanView)
    await flushPromises()

    // 编辑保存
    ;(wrapper.vm as any).editForm.name = '新看板'
    await (wrapper.vm as any).handleSaveEdit()
    expect(boardStoreMock.editBoard).toHaveBeenCalledWith(1, expect.objectContaining({ name: '新看板' }))

    // 创建泳道
    ;(wrapper.vm as any).createListForm.name = '进行中'
    await (wrapper.vm as any).handleCreateList()
    expect(boardStoreMock.addList).toHaveBeenCalledWith(1, { name: '进行中' })

    // 添加任务含子任务（子任务使用直接 API 调用，不经过 store）
    await (wrapper.vm as any).handleAddTaskSubmit({
      title: '新任务',
      description: '描述',
      priority: 'high',
      due_date: '2024-01-01T00:00:00Z',
      assignee_id: 1,
      participant_ids: [2],
      items: [] // 不测试子任务，因为使用的是直接 API 调用
    })
    expect(taskStoreMock.addTask).toHaveBeenCalled()

    // 拖拽排序跨列表
    await (wrapper.vm as any).handleDragChange(
      { added: { element: { id: 99, list_id: 10, items: [] }, newIndex: 0 } },
      10
    )
    expect(taskStoreMock.reorderTaskList).toHaveBeenCalledWith(1, expect.any(Object))

    // 更新负责人/参与人
    await (wrapper.vm as any).handleUpdateAssignee(1, 2)
    expect(taskStoreMock.editTask).toHaveBeenCalledWith(1, 1, { assignee_id: 2 })
    await (wrapper.vm as any).handleUpdateParticipants(1, [2])
    expect(taskStoreMock.editTask).toHaveBeenCalledWith(1, 1, { participant_ids: [2] })

    // 延期
    taskStoreMock.tasks = [{ id: 1, due_date: '2024-01-01T00:00:00Z' } as any]
    await (wrapper.vm as any).handlePostpone(1, 1)
    expect(taskStoreMock.editTask).toHaveBeenCalled()

    // 删除泳道 - 测试密码确认流程
    // Mock confirmWithPassword 立即执行回调（模拟密码验证成功）
    mockConfirmWithPassword.mockImplementation((callback: Function) => {
      callback()
    })
    await (wrapper.vm as any).handleDeleteList(10)
    expect(mockConfirmWithPassword).toHaveBeenCalled()
    expect(boardStoreMock.removeList).toHaveBeenCalledWith(1, 10)
  })

  it('异常分支与任务细节操作', async () => {
    boardStoreMock.fetchBoardDetail.mockRejectedValueOnce({ response: { status: 403 } })
    const errorWrapper = mount(BoardKanbanView)
    await flushPromises()
    expect(messageMocks.error).toHaveBeenCalled()
    expect(mockPush).toHaveBeenCalledWith('/boards')

    const wrapper = mount(BoardKanbanView)
    await flushPromises()

    // 打开编辑并取消/保存列表名
    ;(wrapper.vm as any).startEditList({ id: 10, name: '待办' })
    ;(wrapper.vm as any).editingListName = ''
    await (wrapper.vm as any).saveListName(10)
    expect(messageMocks.warning).toHaveBeenCalled()

    ;(wrapper.vm as any).editingListName = '待办'
    await (wrapper.vm as any).saveListName(10)
    expect((wrapper.vm as any).editingListId).toBeNull()

    ;(wrapper.vm as any).editingListName = '新的泳道'
    await (wrapper.vm as any).saveListName(10)
    expect(boardStoreMock.editList).toHaveBeenCalledWith(1, 10, { name: '新的泳道' })

    // 任务操作
    await (wrapper.vm as any).handleToggleItem(1, { id: 1, completed: false })
    expect(taskStoreMock.editTaskItem).toHaveBeenCalledWith(1, 1, { completed: true })
    await (wrapper.vm as any).handleToggleAll(1, true)
    expect(taskStoreMock.batchEditTaskItems).toHaveBeenCalledWith(1, true)
    await (wrapper.vm as any).handleAddItem(1, '子任务')
    expect(taskStoreMock.addTaskItem).toHaveBeenCalledWith(1, { title: '子任务' })

    // 任务详情开关
    const task = { id: 99, items: [] } as any
    ;(wrapper.vm as any).handleEditTask(task)
    expect(taskStoreMock.currentTask).toEqual(task)
    expect((wrapper.vm as any).showTaskDetail).toBe(true)
    ;(wrapper.vm as any).closeTaskDetail()
    expect(taskStoreMock.clearCurrentTask).toHaveBeenCalled()

    // 测试返回功能
    ;(wrapper.vm as any).goBack()
    expect(mockPush).toHaveBeenCalledWith('/boards')
  })

  it('删除看板完整流程', async () => {
    const wrapper = mount(BoardKanbanView)
    await flushPromises()

    // 设置看板名称和密码
    ;(wrapper.vm as any).deleteBoardName = '测试看板'
    ;(wrapper.vm as any).deletePassword = 'password123'
    ;(wrapper.vm as any).deleteStage = 'password'

    // Mock login API 成功
    const { login } = await import('@/api/auth')
    vi.mocked(login).mockResolvedValueOnce({ data: {} } as any)

    // 执行删除
    await (wrapper.vm as any).handleDeleteBoard()

    // 验证密码验证被调用
    expect(login).toHaveBeenCalledWith({
      username: userStoreMock.userInfo.username,
      password: 'password123',
      remember_me: false
    })

    // 验证 removeBoard 被调用
    expect(boardStoreMock.removeBoard).toHaveBeenCalledWith(1)
  })

  it('删除看板验证失败场景', async () => {
    const wrapper = mount(BoardKanbanView)
    await flushPromises()

    // 测试：未到密码阶段
    ;(wrapper.vm as any).deleteStage = 'initial'
    await (wrapper.vm as any).handleDeleteBoard()
    expect(messageMocks.warning).toHaveBeenCalledWith('请先完成名称确认')

    // 测试：看板名称不匹配
    ;(wrapper.vm as any).deleteStage = 'password'
    ;(wrapper.vm as any).deleteBoardName = '错误的名称'
    await (wrapper.vm as any).handleDeleteBoard()
    expect(messageMocks.warning).toHaveBeenCalledWith('请输入正确的看板名称确认删除')

    // 测试：密码为空
    ;(wrapper.vm as any).deleteBoardName = '测试看板'
    ;(wrapper.vm as any).deletePassword = ''
    await (wrapper.vm as any).handleDeleteBoard()
    expect(messageMocks.warning).toHaveBeenCalledWith('请输入密码')

    // 测试：密码验证失败
    ;(wrapper.vm as any).deletePassword = 'wrongpassword'
    const { login } = await import('@/api/auth')
    vi.mocked(login).mockRejectedValueOnce({ response: { data: { detail: '密码错误' } } })
    await (wrapper.vm as any).handleDeleteBoard()
    expect(messageMocks.error).toHaveBeenCalledWith('密码错误')
    expect(boardStoreMock.removeBoard).not.toHaveBeenCalled()
  })

  describe('动态同步功能', () => {
    beforeEach(() => {
      vi.useFakeTimers()
    })

    afterEach(() => {
      vi.useRealTimers()
    })

    it('组件挂载后启动5秒间隔同步定时器', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()

      // 初始加载调用一次
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(1)

      // 5秒后应该再次调用
      vi.advanceTimersByTime(5000)
      await flushPromises()
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(2)

      // 再过5秒再次调用
      vi.advanceTimersByTime(5000)
      await flushPromises()
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(3)

      wrapper.unmount()
    })

    it('用户编辑中（弹窗打开）不触发同步', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()

      // 初始加载
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(1)

      // 打开任务详情弹窗
      ;(wrapper.vm as any).showTaskDetail = true
      await flushPromises()

      // 5秒后不应该触发同步（因为正在编辑）
      vi.advanceTimersByTime(5000)
      await flushPromises()
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(1)

      // 关闭弹窗后应该恢复同步
      ;(wrapper.vm as any).showTaskDetail = false
      await flushPromises()

      vi.advanceTimersByTime(5000)
      await flushPromises()
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(2)

      wrapper.unmount()
    })

    it('打开编辑看板弹窗时不触发同步', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(1)

      ;(wrapper.vm as any).showEditModal = true
      await flushPromises()

      vi.advanceTimersByTime(5000)
      await flushPromises()
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(1)

      wrapper.unmount()
    })

    it('打开添加任务弹窗时不触发同步', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(1)

      ;(wrapper.vm as any).showAddTaskModal = true
      await flushPromises()

      vi.advanceTimersByTime(5000)
      await flushPromises()
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(1)

      wrapper.unmount()
    })

    it('组件卸载后停止同步定时器', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(1)

      wrapper.unmount()

      // 卸载后即使过了5秒也不应该再调用
      vi.advanceTimersByTime(5000)
      await flushPromises()
      expect(taskStoreMock.fetchTasks).toHaveBeenCalledTimes(1)
    })

    it('同步失败时静默处理不影响用户', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()

      // 模拟同步失败
      taskStoreMock.fetchTasks.mockRejectedValueOnce(new Error('网络错误'))

      // 5秒后触发同步，失败但不应该弹出错误提示
      vi.advanceTimersByTime(5000)
      await flushPromises()

      // 不应该调用 error message
      expect(messageMocks.error).not.toHaveBeenCalledWith(expect.stringContaining('同步'))

      wrapper.unmount()
    })
  })

  describe('泳道拖拽排序功能', () => {
    beforeEach(() => {
      // 设置多个泳道用于排序测试
      boardStoreMock.currentLists = [
        { id: 10, name: '待办', position: 1 },
        { id: 11, name: '进行中', position: 2 },
        { id: 12, name: '已完成', position: 3 }
      ]
    })

    it('拖拽开始时设置isDraggingList为true', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()

      expect((wrapper.vm as any).isDraggingList).toBe(false)
      ;(wrapper.vm as any).handleListDragStart()
      expect((wrapper.vm as any).isDraggingList).toBe(true)
    })

    it('拖拽结束后调用reorderLists API保存排序', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()

      // 模拟拖拽：将第一个泳道移动到第三个位置
      ;(wrapper.vm as any).localLists = [
        { id: 11, name: '进行中', position: 2 },
        { id: 12, name: '已完成', position: 3 },
        { id: 10, name: '待办', position: 1 }
      ]
      ;(wrapper.vm as any).isDraggingList = true

      await (wrapper.vm as any).handleListDragEnd()

      expect(boardStoreMock.reorderLists).toHaveBeenCalledWith(1, {
        items: [
          { id: 11, position: 1 },
          { id: 12, position: 2 },
          { id: 10, position: 3 }
        ]
      })
      expect((wrapper.vm as any).isDraggingList).toBe(false)
      // 验证localLists与store同步
      expect((wrapper.vm as any).localLists).toEqual(boardStoreMock.currentLists)
    })

    it('排序API成功后localLists与后端返回的顺序同步', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()

      // 模拟拖拽：将第一个泳道移动到第三个位置
      ;(wrapper.vm as any).localLists = [
        { id: 11, name: '进行中', position: 2 },
        { id: 12, name: '已完成', position: 3 },
        { id: 10, name: '待办', position: 1 }
      ]
      ;(wrapper.vm as any).isDraggingList = true

      // 模拟后端返回调整后的顺序（与前端请求不同）
      const serverAdjustedOrder = [
        { id: 10, name: '待办', position: 1 },
        { id: 11, name: '进行中', position: 2 },
        { id: 12, name: '已完成', position: 3 }
      ]
      boardStoreMock.reorderLists.mockImplementationOnce(async () => {
        // 模拟store更新为后端返回的顺序
        boardStoreMock.currentLists = serverAdjustedOrder
      })

      await (wrapper.vm as any).handleListDragEnd()

      // localLists应该与后端返回的顺序同步，而不是保持乐观更新的顺序
      expect((wrapper.vm as any).localLists).toEqual(serverAdjustedOrder)
      expect((wrapper.vm as any).isDraggingList).toBe(false)
    })

    it('排序API失败时回滚本地状态并提示错误', async () => {
      boardStoreMock.reorderLists.mockRejectedValueOnce(new Error('排序失败'))

      const wrapper = mount(BoardKanbanView)
      await flushPromises()

      const originalLists = [...boardStoreMock.currentLists]

      // 模拟拖拽改变顺序
      ;(wrapper.vm as any).localLists = [
        { id: 12, name: '已完成', position: 3 },
        { id: 10, name: '待办', position: 1 },
        { id: 11, name: '进行中', position: 2 }
      ]
      ;(wrapper.vm as any).isDraggingList = true

      await (wrapper.vm as any).handleListDragEnd()

      // 应该显示错误提示
      expect(messageMocks.error).toHaveBeenCalledWith('排序保存失败')
      // 本地状态应该回滚到store中的原始状态
      expect((wrapper.vm as any).localLists).toEqual(originalLists)
    })

    it('localLists初始化时与store同步', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()

      // 初始同步：localLists 应该与 store.currentLists 内容一致
      expect((wrapper.vm as any).localLists.length).toBe(3)
      expect((wrapper.vm as any).localLists[0].id).toBe(10)
      expect((wrapper.vm as any).localLists[1].id).toBe(11)
      expect((wrapper.vm as any).localLists[2].id).toBe(12)
    })

    it('拖拽中localLists保持独立不受影响', async () => {
      const wrapper = mount(BoardKanbanView)
      await flushPromises()

      // 初始状态
      expect((wrapper.vm as any).localLists.length).toBe(3)

      // 开始拖拽并手动修改 localLists 顺序
      ;(wrapper.vm as any).isDraggingList = true
      ;(wrapper.vm as any).localLists = [
        { id: 12, name: '已完成', position: 3 },
        { id: 10, name: '待办', position: 1 }
      ]
      await flushPromises()

      // 拖拽中 localLists 应保持手动修改的状态
      expect((wrapper.vm as any).localLists.length).toBe(2)
      expect((wrapper.vm as any).localLists[0].id).toBe(12)
    })

    it('非管理员无法拖拽排序泳道', async () => {
      // 设置为非管理员
      permissionStoreMock.canManageBoard.mockReturnValue(false)
      teamStoreMock.currentMembers = [
        { user_id: 1, role: 'member', user: { id: 1, display_name: '用户1' } }
      ]

      const wrapper = mount(BoardKanbanView)
      await flushPromises()

      // isAdmin应该为false
      expect((wrapper.vm as any).isAdmin).toBe(false)

      // 恢复mock
      permissionStoreMock.canManageBoard.mockReturnValue(true)
      teamStoreMock.currentMembers = [
        { user_id: 1, role: 'admin', user: { id: 1, display_name: '用户1' } }
      ]
    })
  })
})
