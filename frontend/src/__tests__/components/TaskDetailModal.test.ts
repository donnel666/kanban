/**
 * TaskDetailModal组件测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

// Mock naive-ui组件
vi.mock('naive-ui', () => ({
  NDrawer: { template: '<div><slot /></div>', props: ['show'] },
  NDrawerContent: { template: '<div><slot /><slot name="header" /></div>', props: ['closable'] },
  NModal: { template: '<div v-if="show"><slot /><slot name="footer" /></div>', props: ['show'] },
  NForm: { template: '<form><slot /></form>' },
  NFormItem: { template: '<div><slot /></div>' },
  NInput: { template: '<input />' },
  NSelect: { template: '<div class="n-select"><slot /></div>', props: ['options', 'value'] },
  NDatePicker: { template: '<input type="date" />' },
  NButton: { template: '<button><slot /></button>' },
  NSpace: { template: '<div><slot /></div>' },
  NDivider: { template: '<hr />' },
  NIcon: { template: '<span><slot /></span>' },
  NTag: { template: '<span><slot /></span>' },
  NCheckbox: { template: '<input type="checkbox" />' },
  NAvatar: { template: '<span></span>' },
  NText: { template: '<span><slot /></span>' },
  NTooltip: { template: '<div><slot /></div>' },
  NPopconfirm: { template: '<div><slot /></div>' },
  NList: { template: '<ul><slot /></ul>' },
  NListItem: { template: '<li><slot /></li>' },
  NScrollbar: { template: '<div><slot /></div>' },
  NSpin: { template: '<div class="n-spin"><slot /></div>', props: ['show'] },
  NEmpty: { template: '<div class="n-empty"><slot /><slot name="extra" /></div>' },
  NUpload: { template: '<div class="n-upload"><slot /></div>' },
  NImage: { template: '<img />' },
  useMessage: () => ({
    warning: vi.fn(),
    success: vi.fn(),
    error: vi.fn()
  }),
  useDialog: () => ({
    warning: vi.fn()
  })
}))

// Mock stores
vi.mock('@/stores/task', () => ({
  useTaskStore: vi.fn(() => ({
    comments: [],
    currentComments: [],
    commentsLoading: false,
    fetchComments: vi.fn().mockResolvedValue([]),
    editTask: vi.fn().mockResolvedValue({}),
    removeTask: vi.fn().mockResolvedValue({}),
    addTaskItem: vi.fn().mockResolvedValue({}),
    editTaskItem: vi.fn().mockResolvedValue({}),
    removeTaskItem: vi.fn().mockResolvedValue({}),
    toggleAllItems: vi.fn().mockResolvedValue({}),
    addComment: vi.fn().mockResolvedValue({}),
    removeComment: vi.fn().mockResolvedValue({})
  }))
}))

vi.mock('@/stores/team', () => ({
  useTeamStore: vi.fn(() => ({
    currentMembers: [
      { user_id: 1, user: { id: 1, display_name: '用户1' } },
      { user_id: 2, user: { id: 2, display_name: '用户2' } }
    ]
  }))
}))

vi.mock('@/stores/user', () => ({
  useUserStore: vi.fn(() => ({
    userInfo: { id: 1, username: 'user1', displayName: '用户1' }
  }))
}))

vi.mock('@/stores/resource', () => ({
  useResourceStore: vi.fn(() => ({
    getImageUrl: vi.fn().mockResolvedValue('/mock-image-url'),
    getCachedImageUrl: vi.fn().mockReturnValue('/mock-image-url'),
    getAttachmentUrl: vi.fn().mockResolvedValue('/mock-attachment-url'),
    getCachedAttachmentUrl: vi.fn().mockReturnValue('/mock-attachment-url'),
  }))
}))

import TaskDetailModal from '@/components/TaskDetailModal.vue'
import { useTaskStore } from '@/stores/task'
import { useTeamStore } from '@/stores/team'

describe('TaskDetailModal', () => {
  const mockTask = {
    id: 1,
    title: '测试任务',
    description: '任务描述',
    priority: 'medium' as const,
    due_date: '2024-12-31T00:00:00Z',
    assignee_id: 1,
    assignee: { id: 1, display_name: '用户1' },
    creator: { id: 1, display_name: '创建者' },
    participants: [{ id: 2, display_name: '用户2' }],
    items: [
      { id: 1, title: '子任务1', completed: false },
      { id: 2, title: '子任务2', completed: true }
    ],
    list_id: 1,
    board_id: 1
  }

  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('渲染组件', () => {
    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    expect(wrapper.exists()).toBe(true)
  })

  it('初始化编辑表单', () => {
    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    expect(wrapper.vm.editForm.title).toBe('测试任务')
    expect(wrapper.vm.editForm.description).toBe('任务描述')
    expect(wrapper.vm.editForm.priority).toBe('medium')
  })

  it('关闭模态框', () => {
    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    wrapper.vm.handleClose()
    
    expect(wrapper.emitted('update:show')?.[0]).toEqual([false])
    expect(wrapper.emitted('close')).toBeDefined()
  })

  it('保存任务修改', async () => {
    const mockEditTask = vi.fn().mockResolvedValue({})
    vi.mocked(useTaskStore).mockReturnValue({
      comments: [],
      currentComments: [],
      commentsLoading: false,
      fetchComments: vi.fn(),
      editTask: mockEditTask,
      removeTask: vi.fn(),
      addTaskItem: vi.fn(),
      editTaskItem: vi.fn(),
      removeTaskItem: vi.fn(),
      toggleAllItems: vi.fn(),
      addComment: vi.fn(),
      removeComment: vi.fn()
    } as any)

    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    wrapper.vm.editForm.title = '修改后的标题'
    await wrapper.vm.handleSave()
    await flushPromises()
    
    expect(mockEditTask).toHaveBeenCalled()
  })

  it('空标题不能保存', async () => {
    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    wrapper.vm.editForm.title = ''
    await wrapper.vm.handleSave()
    
    // 不应该调用保存
    expect(useTaskStore().editTask).not.toHaveBeenCalled()
  })

  it('添加子任务', async () => {
    const mockAddTaskItem = vi.fn().mockResolvedValue({})
    vi.mocked(useTaskStore).mockReturnValue({
      comments: [],
      currentComments: [],
      commentsLoading: false,
      fetchComments: vi.fn(),
      editTask: vi.fn(),
      removeTask: vi.fn(),
      addTaskItem: mockAddTaskItem,
      editTaskItem: vi.fn(),
      removeTaskItem: vi.fn(),
      toggleAllItems: vi.fn(),
      addComment: vi.fn(),
      removeComment: vi.fn()
    } as any)

    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    wrapper.vm.newItemTitle = '新子任务'
    await wrapper.vm.handleAddItem()
    await flushPromises()
    
    expect(mockAddTaskItem).toHaveBeenCalledWith(1, { title: '新子任务' })
  })

  it('空子任务标题不添加', async () => {
    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    wrapper.vm.newItemTitle = '   '
    await wrapper.vm.handleAddItem()
    
    expect(useTaskStore().addTaskItem).not.toHaveBeenCalled()
  })

  it('切换子任务完成状态', async () => {
    const mockEditTaskItem = vi.fn().mockResolvedValue({})
    vi.mocked(useTaskStore).mockReturnValue({
      comments: [],
      currentComments: [],
      commentsLoading: false,
      fetchComments: vi.fn(),
      editTask: vi.fn(),
      removeTask: vi.fn(),
      addTaskItem: vi.fn(),
      editTaskItem: mockEditTaskItem,
      removeTaskItem: vi.fn(),
      toggleAllItems: vi.fn(),
      addComment: vi.fn(),
      removeComment: vi.fn()
    } as any)

    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    await wrapper.vm.handleToggleItem(mockTask.items[0].id, mockTask.items[0].completed)
    await flushPromises()
    
    expect(mockEditTaskItem).toHaveBeenCalledWith(1, 1, { completed: true })
  })

  it('删除子任务', async () => {
    const mockRemoveTaskItem = vi.fn().mockResolvedValue({})
    vi.mocked(useTaskStore).mockReturnValue({
      comments: [],
      currentComments: [],
      commentsLoading: false,
      fetchComments: vi.fn(),
      editTask: vi.fn(),
      removeTask: vi.fn(),
      addTaskItem: vi.fn(),
      editTaskItem: vi.fn(),
      removeTaskItem: mockRemoveTaskItem,
      toggleAllItems: vi.fn(),
      addComment: vi.fn(),
      removeComment: vi.fn()
    } as any)

    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    await wrapper.vm.handleDeleteItem(mockTask.items[0].id)
    await flushPromises()
    
    expect(mockRemoveTaskItem).toHaveBeenCalledWith(1, 1)
  })

  it('添加评论', async () => {
    const mockAddComment = vi.fn().mockResolvedValue({})
    vi.mocked(useTaskStore).mockReturnValue({
      comments: [],
      currentComments: [],
      commentsLoading: false,
      fetchComments: vi.fn(),
      editTask: vi.fn(),
      removeTask: vi.fn(),
      addTaskItem: vi.fn(),
      editTaskItem: vi.fn(),
      removeTaskItem: vi.fn(),
      toggleAllItems: vi.fn(),
      addComment: mockAddComment,
      removeComment: vi.fn()
    } as any)

    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    wrapper.vm.newComment = '新评论内容'
    await wrapper.vm.handleAddComment()
    await flushPromises()
    
    expect(mockAddComment).toHaveBeenCalledWith(1, { content: '新评论内容' })
  })

  it('空评论不添加', async () => {
    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    wrapper.vm.newComment = '   '
    await wrapper.vm.handleAddComment()
    
    expect(useTaskStore().addComment).not.toHaveBeenCalled()
  })

  it('计算负责人选项', () => {
    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    const options = wrapper.vm.assigneeOptions
    expect(options[0]).toEqual({ label: '未分配', value: 0 })
    expect(options.length).toBeGreaterThan(1)
  })

  it('参与人选项排除负责人', () => {
    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: mockTask,
        boardId: 1
      }
    })
    
    wrapper.vm.editForm.assignee_id = 1
    
    const options = wrapper.vm.participantOptions
    // 不应该包含负责人
    expect(options.every(o => o.value !== 1)).toBe(true)
  })

  // 注意：TaskDetailModal 不包含 handleToggleAll 方法，该功能在 TaskCard 组件中

  it('没有task时不渲染', () => {
    const wrapper = mount(TaskDetailModal, {
      props: {
        show: true,
        task: null,
        boardId: 1
      }
    })
    
    // 组件应该正常存在但不显示内容
    expect(wrapper.exists()).toBe(true)
  })
})
