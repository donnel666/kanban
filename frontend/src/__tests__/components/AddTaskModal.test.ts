/**
 * AddTaskModal组件测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

// Mock naive-ui组件
vi.mock('naive-ui', () => ({
  NModal: { template: '<div v-if="show"><slot /><slot name="footer" /></div>', props: ['show'] },
  NForm: { template: '<form><slot /></form>' },
  NFormItem: { template: '<div><slot /></div>' },
  NInput: { template: '<input />' },
  NSelect: { template: '<div class="n-select"><slot /></div>', props: ['options', 'value'] },
  NDatePicker: { template: '<input type="date" />' },
  NButton: { template: '<button><slot /></button>' },
  NButtonGroup: { template: '<div><slot /></div>' },
  NSpace: { template: '<div><slot /></div>' },
  NDivider: { template: '<hr />' },
  NIcon: { template: '<span><slot /></span>' },
  NDropdown: { template: '<div><slot /></div>' },
  NColorPicker: { template: '<input type="color" />' },
  NPopover: { template: '<div><slot /></div>' },
  NTooltip: { template: '<div><slot /></div>' },
  NUpload: { template: '<div><slot /></div>' },
  useMessage: () => ({ error: vi.fn(), success: vi.fn(), warning: vi.fn() })
}))

import AddTaskModal from '@/components/AddTaskModal.vue'

describe('AddTaskModal', () => {
  const mockMembers = [
    { id: 1, username: 'user1', display_name: '用户1' },
    { id: 2, username: 'user2', display_name: '用户2' }
  ]

  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('渲染组件', () => {
    const wrapper = mount(AddTaskModal, {
      props: {
        show: true,
        listId: 1,
        members: mockMembers
      }
    })
    expect(wrapper.exists()).toBe(true)
  })

  it('初始化表单数据', () => {
    const wrapper = mount(AddTaskModal, {
      props: {
        show: true,
        listId: 1,
        members: mockMembers
      }
    })
    
    expect(wrapper.vm.formData.title).toBe('')
    expect(wrapper.vm.formData.priority).toBe('none')
    expect(wrapper.vm.formData.assignee_id).toBe(null)
  })

  it('添加子任务', () => {
    const wrapper = mount(AddTaskModal, {
      props: {
        show: true,
        listId: 1,
        members: mockMembers
      }
    })
    
    wrapper.vm.newSubTask = '子任务1'
    wrapper.vm.addSubTask()
    
    expect(wrapper.vm.subTasks).toContain('子任务1')
    expect(wrapper.vm.newSubTask).toBe('')
  })

  it('空子任务不添加', () => {
    const wrapper = mount(AddTaskModal, {
      props: {
        show: true,
        listId: 1,
        members: mockMembers
      }
    })
    
    wrapper.vm.newSubTask = '   '
    wrapper.vm.addSubTask()
    
    expect(wrapper.vm.subTasks.length).toBe(0)
  })

  it('删除子任务', () => {
    const wrapper = mount(AddTaskModal, {
      props: {
        show: true,
        listId: 1,
        members: mockMembers
      }
    })
    
    wrapper.vm.subTasks = ['子任务1', '子任务2']
    wrapper.vm.removeSubTask(0)
    
    expect(wrapper.vm.subTasks).toEqual(['子任务2'])
  })

  it('关闭模态框发出事件', () => {
    const wrapper = mount(AddTaskModal, {
      props: {
        show: true,
        listId: 1,
        members: mockMembers
      }
    })
    
    wrapper.vm.handleClose()
    
    expect(wrapper.emitted('update:show')?.[0]).toEqual([false])
  })

  it('计算成员选项', () => {
    const wrapper = mount(AddTaskModal, {
      props: {
        show: true,
        listId: 1,
        members: mockMembers
      }
    })
    
    expect(wrapper.vm.memberOptions).toEqual([
      { label: '用户1', value: 1 },
      { label: '用户2', value: 2 }
    ])
  })

  it('参与人选项排除负责人', () => {
    const wrapper = mount(AddTaskModal, {
      props: {
        show: true,
        listId: 1,
        members: mockMembers
      }
    })
    
    wrapper.vm.formData.assignee_id = 1
    
    expect(wrapper.vm.participantMemberOptions).toEqual([
      { label: '用户2', value: 2 }
    ])
  })

  it('子任务回车添加', () => {
    const wrapper = mount(AddTaskModal, {
      props: {
        show: true,
        listId: 1,
        members: mockMembers
      }
    })
    
    wrapper.vm.newSubTask = '新子任务'
    
    const event = new KeyboardEvent('keydown', { key: 'Enter' })
    event.preventDefault = vi.fn()
    
    wrapper.vm.handleSubTaskKeydown(event)
    
    expect(event.preventDefault).toHaveBeenCalled()
    expect(wrapper.vm.subTasks).toContain('新子任务')
  })

  it('非回车键不添加子任务', () => {
    const wrapper = mount(AddTaskModal, {
      props: {
        show: true,
        listId: 1,
        members: mockMembers
      }
    })
    
    wrapper.vm.newSubTask = '新子任务'
    
    const event = new KeyboardEvent('keydown', { key: 'Tab' })
    wrapper.vm.handleSubTaskKeydown(event)
    
    // 不应该添加子任务
    expect(wrapper.vm.subTasks.length).toBe(0)
    expect(wrapper.vm.newSubTask).toBe('新子任务')
  })
})
