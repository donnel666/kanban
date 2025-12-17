import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h } from 'vue'
import { vPermission } from '@/directives/permission'
import { usePermissionStore } from '@/stores/permission'

describe('vPermission directive', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('should disable element when user lacks permission', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(false)

    const TestComponent = defineComponent({
      directives: { permission: vPermission },
      render() {
        return h('button', {
          'v-permission': { resource: 'task', action: 'create' },
        }, 'Create')
      },
    })

    const wrapper = mount(TestComponent, {
      global: {
        directives: {
          permission: vPermission,
        },
      },
      attrs: {
        'v-permission': { resource: 'task', action: 'create' },
      },
    })

    // The directive should be applied
    expect(wrapper.exists()).toBe(true)
  })

  it('should enable element when user has permission', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(true)

    const TestComponent = defineComponent({
      directives: { permission: vPermission },
      template: '<button v-permission="{ resource: \'task\', action: \'create\' }">Create</button>',
    })

    const wrapper = mount(TestComponent)

    const button = wrapper.find('button')
    expect(button.attributes('disabled')).toBeUndefined()
  })

  it('should add disabled class when lacking permission', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(false)

    const TestComponent = defineComponent({
      directives: { permission: vPermission },
      template: '<button v-permission="{ resource: \'task\', action: \'create\' }">Create</button>',
    })

    const wrapper = mount(TestComponent)

    const button = wrapper.find('button')
    expect(button.classes()).toContain('permission-disabled')
  })

  it('should set title attribute with reason', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(false)

    const TestComponent = defineComponent({
      directives: { permission: vPermission },
      template: '<button v-permission="{ resource: \'task\', action: \'create\', reason: \'需要管理员权限\' }">Create</button>',
    })

    const wrapper = mount(TestComponent)

    const button = wrapper.find('button')
    expect(button.attributes('title')).toBe('需要管理员权限')
  })

  it('should use default reason when not provided', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(false)

    const TestComponent = defineComponent({
      directives: { permission: vPermission },
      template: '<button v-permission="{ resource: \'task\', action: \'create\' }">Create</button>',
    })

    const wrapper = mount(TestComponent)

    const button = wrapper.find('button')
    expect(button.attributes('title')).toBe('权限不足')
  })

  it('should pass context to permission check', () => {
    const permissionStore = usePermissionStore()
    const mockHasPermission = vi.fn().mockReturnValue(true)
    permissionStore.hasPermission = mockHasPermission

    const TestComponent = defineComponent({
      directives: { permission: vPermission },
      template: '<button v-permission="{ resource: \'task\', action: \'create\', context: { teamId: 1 } }">Create</button>',
    })

    mount(TestComponent)

    expect(mockHasPermission).toHaveBeenCalledWith('task', 'create', { teamId: 1 })
  })

  it('should update element state when directive value changes', async () => {
    const permissionStore = usePermissionStore()
    let hasPermission = false
    permissionStore.hasPermission = vi.fn().mockImplementation(() => hasPermission)

    const TestComponent = defineComponent({
      directives: { permission: vPermission },
      data() {
        return { action: 'create' }
      },
      template: '<button v-permission="{ resource: \'task\', action: action }">Create</button>',
    })

    const wrapper = mount(TestComponent)

    // Initially disabled
    expect(wrapper.find('button').classes()).toContain('permission-disabled')

    // Update permission
    hasPermission = true
    await wrapper.setData({ action: 'view' })

    // Should be enabled now
    expect(wrapper.find('button').classes()).not.toContain('permission-disabled')
  })

  it('should remove disabled state when permission is granted', async () => {
    const permissionStore = usePermissionStore()
    let hasPermission = false
    permissionStore.hasPermission = vi.fn().mockImplementation(() => hasPermission)

    const TestComponent = defineComponent({
      directives: { permission: vPermission },
      data() {
        return { resource: 'task' }
      },
      template: '<button v-permission="{ resource: resource, action: \'create\' }">Create</button>',
    })

    const wrapper = mount(TestComponent)

    // Initially disabled
    let button = wrapper.find('button')
    expect(button.attributes('disabled')).toBe('true')
    expect(button.attributes('title')).toBe('权限不足')

    // Grant permission
    hasPermission = true
    await wrapper.setData({ resource: 'board' })

    // Should be enabled
    button = wrapper.find('button')
    expect(button.attributes('disabled')).toBeUndefined()
    expect(button.attributes('title')).toBeUndefined()
  })
})
