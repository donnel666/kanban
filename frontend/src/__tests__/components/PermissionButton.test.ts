import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PermissionButton from '@/components/PermissionButton.vue'
import { usePermissionStore } from '@/stores/permission'

// Mock naive-ui components
vi.mock('naive-ui', () => ({
  NButton: {
    name: 'NButton',
    template: '<button :disabled="disabled" :class="$attrs.class"><slot /></button>',
    props: ['disabled'],
  },
  NTooltip: {
    name: 'NTooltip',
    template: '<div><slot name="trigger" /><span v-if="!disabled" class="tooltip"><slot /></span></div>',
    props: ['disabled', 'placement'],
  },
}))

describe('PermissionButton', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('should render button with slot content', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(true)

    const wrapper = mount(PermissionButton, {
      props: {
        resource: 'task',
        action: 'create',
      },
      slots: {
        default: '创建任务',
      },
    })

    expect(wrapper.text()).toContain('创建任务')
  })

  it('should enable button when user has permission', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(true)

    const wrapper = mount(PermissionButton, {
      props: {
        resource: 'task',
        action: 'create',
      },
    })

    const button = wrapper.find('button')
    expect(button.attributes('disabled')).toBeUndefined()
  })

  it('should disable button when user lacks permission', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(false)

    const wrapper = mount(PermissionButton, {
      props: {
        resource: 'task',
        action: 'create',
      },
    })

    const button = wrapper.find('button')
    expect(button.attributes('disabled')).toBe('')
  })

  it('should disable button when disabled prop is true', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(true)

    const wrapper = mount(PermissionButton, {
      props: {
        resource: 'task',
        action: 'create',
        disabled: true,
      },
    })

    const button = wrapper.find('button')
    expect(button.attributes('disabled')).toBe('')
  })

  it('should show tooltip when user lacks permission', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(false)

    const wrapper = mount(PermissionButton, {
      props: {
        resource: 'task',
        action: 'create',
        disabledReason: '您没有创建任务的权限',
      },
    })

    expect(wrapper.text()).toContain('您没有创建任务的权限')
  })

  it('should use default disabled reason', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(false)

    const wrapper = mount(PermissionButton, {
      props: {
        resource: 'task',
        action: 'create',
      },
    })

    expect(wrapper.text()).toContain('权限不足')
  })

  it('should pass context to permission check', () => {
    const permissionStore = usePermissionStore()
    const mockHasPermission = vi.fn().mockReturnValue(true)
    permissionStore.hasPermission = mockHasPermission

    const context = { teamId: 1, boardId: 2 }

    mount(PermissionButton, {
      props: {
        resource: 'task',
        action: 'create',
        context,
      },
    })

    expect(mockHasPermission).toHaveBeenCalledWith('task', 'create', context)
  })

  it('should add permission-disabled class when lacking permission', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(false)

    const wrapper = mount(PermissionButton, {
      props: {
        resource: 'task',
        action: 'create',
      },
    })

    const button = wrapper.find('button')
    expect(button.classes()).toContain('permission-disabled')
  })

  it('should not add permission-disabled class when has permission', () => {
    const permissionStore = usePermissionStore()
    permissionStore.hasPermission = vi.fn().mockReturnValue(true)

    const wrapper = mount(PermissionButton, {
      props: {
        resource: 'task',
        action: 'create',
      },
    })

    const button = wrapper.find('button')
    expect(button.classes()).not.toContain('permission-disabled')
  })
})
