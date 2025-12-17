/**
 * TaskCard组件测试
 */
import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import TaskCard from '@/components/TaskCard.vue'

// Mock naive-ui组件
vi.mock('naive-ui', () => ({
  NCheckbox: {
    name: 'NCheckbox',
    template: '<input type="checkbox" :checked="checked" @change="$emit(\'update:checked\', !checked)" />',
    props: ['checked']
  },
  NPopselect: {
    name: 'NPopselect',
    template: '<div class="n-popselect"><slot /></div>',
    props: ['value', 'options', 'multiple', 'trigger']
  },
  NButton: {
    name: 'NButton',
    template: '<button @click="$emit(\'click\', $event)"><slot /></button>',
    props: ['text', 'size', 'type']
  },
  NIcon: {
    name: 'NIcon',
    template: '<span class="n-icon"><slot /></span>',
    props: ['size']
  }
}))

// Mock stores - 权限相关
vi.mock('@/stores/permission', () => ({
  usePermissionStore: () => ({
    isSystemAdmin: true,
    isAdmin: true,
    isTaskOwner: () => true,
    isBoardOwner: () => true,
    canManageTeam: () => true
  })
}))

vi.mock('@/stores/board', () => ({
  useBoardStore: () => ({
    currentBoard: { team_id: 1 }
  })
}))

vi.mock('@/stores/user', () => ({
  useUserStore: () => ({
    userInfo: { id: 1 }
  })
}))

describe('TaskCard', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  const createWrapper = (props = {}) => {
    const defaultTask = {
      id: 1,
      title: '测试任务',
      description: '任务描述',
      list_id: 1,
      board_id: 1,
      position: 0,
      priority: 'medium' as const,
      due_date: null,
      assignee_id: null,
      assignee: null,
      creator_id: 1,
      creator: { id: 1, username: 'test', display_name: '测试用户' },
      completed_at: null,
      created_at: '2024-01-01T00:00:00',
      updated_at: '2024-01-01T00:00:00',
      items: [],
      participants: [],
      logs: []
    }

    return mount(TaskCard, {
      props: {
        task: { ...defaultTask, ...props.task },
        members: props.members || []
      }
    })
  }

  describe('渲染', () => {
    it('正确渲染任务标题', () => {
      const wrapper = createWrapper({ task: { title: '我的任务' } })
      expect(wrapper.text()).toContain('我的任务')
    })

    it('显示高优先级圆点', () => {
      const wrapper = createWrapper({ task: { priority: 'high' } })
      const dot = wrapper.find('.priority-dot')
      expect(dot.exists()).toBe(true)
      expect(dot.attributes('title')).toBe('高')
    })

    it('显示中优先级圆点', () => {
      const wrapper = createWrapper({ task: { priority: 'medium' } })
      const dot = wrapper.find('.priority-dot')
      expect(dot.exists()).toBe(true)
      expect(dot.attributes('title')).toBe('中')
    })

    it('显示低优先级圆点', () => {
      const wrapper = createWrapper({ task: { priority: 'low' } })
      const dot = wrapper.find('.priority-dot')
      expect(dot.exists()).toBe(true)
      expect(dot.attributes('title')).toBe('低')
    })

    it('显示无优先级圆点', () => {
      const wrapper = createWrapper({ task: { priority: 'none' } })
      const dot = wrapper.find('.priority-dot')
      expect(dot.exists()).toBe(true)
      expect(dot.attributes('title')).toBe('无')
    })
  })

  describe('子任务', () => {
    it('渲染子任务列表', () => {
      const wrapper = createWrapper({
        task: {
          items: [
            { id: 1, title: '子任务1', completed: false, position: 0 },
            { id: 2, title: '子任务2', completed: true, position: 1 }
          ]
        }
      })
      expect(wrapper.text()).toContain('子任务1')
      expect(wrapper.text()).toContain('子任务2')
    })

    it('显示添加子任务按钮', () => {
      const wrapper = createWrapper()
      expect(wrapper.text()).toContain('添加子任务')
    })
  })

  describe('完成状态', () => {
    it('已完成任务添加completed类', () => {
      const wrapper = createWrapper({
        task: {
          items: [{ id: 1, title: '子任务', completed: true, position: 0 }],
          completed_at: '2024-01-02T00:00:00'
        }
      })
      expect(wrapper.classes()).toContain('completed')
    })

    it('未完成任务无completed类', () => {
      const wrapper = createWrapper({
        task: {
          items: [{ id: 1, title: '子任务', completed: false, position: 0 }]
        }
      })
      expect(wrapper.classes()).not.toContain('completed')
    })
  })

  describe('截止日期', () => {
    it('显示剩余天数', () => {
      const futureDate = new Date()
      futureDate.setDate(futureDate.getDate() + 5)
      const wrapper = createWrapper({
        task: { due_date: futureDate.toISOString() }
      })
      expect(wrapper.text()).toContain('剩余')
    })

    it('已过期显示过期天数', () => {
      const pastDate = new Date()
      pastDate.setDate(pastDate.getDate() - 3)
      const wrapper = createWrapper({
        task: { due_date: pastDate.toISOString() }
      })
      expect(wrapper.text()).toContain('过期')
    })
  })

  describe('事件', () => {
    it('点击编辑按钮触发edit事件', async () => {
      const wrapper = createWrapper()
      await wrapper.find('.edit-btn').trigger('click')
      expect(wrapper.emitted('edit')).toBeTruthy()
    })

    it('toggleAll事件传递正确参数', async () => {
      const wrapper = createWrapper({
        task: {
          items: [{ id: 1, title: '子任务', completed: false, position: 0 }]
        }
      })
      await wrapper.find('.checkbox-wrapper').trigger('click')
      expect(wrapper.emitted('toggleAll')).toBeTruthy()
      expect(wrapper.emitted('toggleAll')?.[0]).toEqual([1, true])
    })
  })

  describe('进度显示', () => {
    it('显示完成进度', () => {
      const wrapper = createWrapper({
        task: {
          items: [
            { id: 1, title: '子任务1', completed: true, position: 0 },
            { id: 2, title: '子任务2', completed: false, position: 1 }
          ]
        }
      })
      expect(wrapper.text()).toContain('1/2')
    })

    it('无子任务时不显示进度', () => {
      const wrapper = createWrapper({ task: { items: [] } })
      expect(wrapper.text()).not.toMatch(/\d+\/\d+/)
    })
  })
})
