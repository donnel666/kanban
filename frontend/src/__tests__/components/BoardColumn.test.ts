/**
 * BoardColumn组件测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

// Mock naive-ui组件
vi.mock('naive-ui', () => ({
  NCard: { template: '<div><slot /><slot name="header" /><slot name="header-extra" /></div>' },
  NButton: { template: '<button><slot /></button>' },
  NIcon: { template: '<span><slot /></span>' },
  NDropdown: { template: '<div><slot /></div>' },
  NEmpty: { template: '<div>空</div>' }
}))

// Mock vuedraggable
vi.mock('vuedraggable', () => ({
  default: { template: '<div><slot /></div>' }
}))

// Mock TaskCard组件
vi.mock('@/components/TaskCard.vue', () => ({
  default: { template: '<div class="task-card"></div>' }
}))

import BoardColumn from '@/components/BoardColumn.vue'

describe('BoardColumn', () => {
  const mockList = {
    id: 1,
    name: '待办',
    board_id: 1,
    position: 0
  }

  const mockTasks = [
    { id: 1, title: '任务1', list_id: 1, position: 0, items: [] },
    { id: 2, title: '任务2', list_id: 1, position: 1, items: [] }
  ]

  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('渲染组件', () => {
    const wrapper = mount(BoardColumn, {
      props: {
        list: mockList,
        tasks: mockTasks,
        members: []
      }
    })
    expect(wrapper.exists()).toBe(true)
  })

  it('显示列表名称', () => {
    const wrapper = mount(BoardColumn, {
      props: {
        list: mockList,
        tasks: mockTasks,
        members: []
      }
    })
    
    expect(wrapper.text()).toContain('待办')
  })

  it('显示任务数量', () => {
    const wrapper = mount(BoardColumn, {
      props: {
        list: mockList,
        tasks: mockTasks,
        members: []
      }
    })
    
    expect(wrapper.text()).toContain('2')
  })

  it('空任务列表显示0', () => {
    const wrapper = mount(BoardColumn, {
      props: {
        list: mockList,
        tasks: [],
        members: []
      }
    })
    
    expect(wrapper.text()).toContain('0')
  })

  it('发出添加任务事件', () => {
    const wrapper = mount(BoardColumn, {
      props: {
        list: mockList,
        tasks: mockTasks,
        members: []
      }
    })
    
    wrapper.vm.handleOpenAddModal()
    expect(wrapper.emitted('openAddModal')?.[0]).toEqual([1])
  })

  it('发出任务点击事件', () => {
    const wrapper = mount(BoardColumn, {
      props: {
        list: mockList,
        tasks: mockTasks,
        members: []
      }
    })
    
    wrapper.vm.handleEditTask(mockTasks[0] as any)
    expect(wrapper.emitted('editTask')?.[0]).toEqual([mockTasks[0]])
  })

  it('触发各类事件', () => {
    const wrapper = mount(BoardColumn, {
      props: {
        list: mockList,
        tasks: mockTasks,
        members: []
      }
    })
    wrapper.vm.handleToggleItem(1, mockTasks[0] as any)
    wrapper.vm.handleToggleAll(1, true)
    wrapper.vm.handleAddItem(1, '标题')
    wrapper.vm.handleUpdateAssignee(1, 2)
    wrapper.vm.handleUpdateParticipants(1, [1, 2])
    wrapper.vm.handlePostpone(1, 1)
    wrapper.vm.handleDragChange({ moved: { element: mockTasks[0] } })

    expect(wrapper.emitted('toggleItem')?.[0]).toEqual([1, mockTasks[0]])
    expect(wrapper.emitted('toggleAll')?.[0]).toEqual([1, true])
    expect(wrapper.emitted('addItem')?.[0]).toEqual([1, '标题'])
    expect(wrapper.emitted('updateAssignee')?.[0]).toEqual([1, 2])
    expect(wrapper.emitted('updateParticipants')?.[0]).toEqual([1, [1, 2]])
    expect(wrapper.emitted('postpone')?.[0]).toEqual([1, 1])
    expect(wrapper.emitted('dragChange')?.[0]).toEqual([{ moved: { element: mockTasks[0] } }, 1])
  })

  it('监听任务变化更新本地排序', async () => {
    const wrapper = mount(BoardColumn, {
      props: {
        list: mockList,
        tasks: [],
        members: []
      }
    })

    // 使用未完成任务（completed_at 为 null）
    const newTasks = [{ id: 3, list_id: 1, items: [], completed_at: null, completed: false, position: 0 }]
    await wrapper.setProps({ tasks: newTasks as any })
    expect((wrapper.vm as any).localIncompleteTasks.length).toBe(1)

    // 使用已完成任务（completed 为 true），它会被过滤到 completedTasks 中
    const completedTasks = [{ id: 3, list_id: 1, items: [{ completed: true }], completed_at: '2024-01-01', completed: true, position: 0 }]
    await wrapper.setProps({ tasks: completedTasks as any })
    // 已完成任务应在 completedTasks 计算属性中，localIncompleteTasks 应为空
    expect((wrapper.vm as any).localIncompleteTasks.length).toBe(0)
    expect((wrapper.vm as any).completedTasks.length).toBe(1)
    expect((wrapper.vm as any).completedTasks[0].completed_at).toBe('2024-01-01')
  })
})
