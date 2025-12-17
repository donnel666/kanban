import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import SettingsView from '@/views/SettingsView.vue'
import { useUserStore } from '@/stores/user'

// Mock naive-ui
vi.mock('naive-ui', () => ({
  useMessage: () => ({
    success: vi.fn(),
    error: vi.fn(),
    warning: vi.fn(),
    info: vi.fn(),
  }),
  useDialog: () => ({
    info: vi.fn(),
  }),
  NButton: {
    name: 'NButton',
    template: '<button :disabled="loading" @click="$emit(\'click\')"><slot /><slot name="icon" /></button>',
    props: ['loading', 'type', 'text'],
  },
  NCard: {
    name: 'NCard',
    template: '<div class="n-card"><div class="title">{{ title }}</div><slot /></div>',
    props: ['title'],
  },
  NForm: {
    name: 'NForm',
    template: '<form><slot /></form>',
    props: ['labelWidth', 'labelPlacement'],
  },
  NFormItem: {
    name: 'NFormItem',
    template: '<div class="n-form-item"><slot /></div>',
    props: ['label'],
  },
  NInput: {
    name: 'NInput',
    template: '<input class="n-input" :value="value" :disabled="disabled" @input="$emit(\'update:value\', $event.target.value)" />',
    props: ['value', 'disabled', 'type', 'placeholder', 'showPasswordOn'],
  },
  NSpace: {
    name: 'NSpace',
    template: '<div class="n-space"><slot /></div>',
    props: ['vertical', 'size'],
  },
  NAvatar: {
    name: 'NAvatar',
    template: '<div class="n-avatar"><slot /></div>',
    props: ['size', 'round', 'src'],
  },
  NUpload: {
    name: 'NUpload',
    template: '<div class="n-upload"><slot /></div>',
    props: ['defaultUpload', 'max', 'fileList', 'customRequest', 'accept'],
  },
  NIcon: {
    name: 'NIcon',
    template: '<span class="n-icon"><slot /></span>',
  },
}))

// Mock API
vi.mock('@/api/profile', () => ({
  updateProfile: vi.fn(),
  changePassword: vi.fn(),
  uploadAvatar: vi.fn(),
}))

// Mock router
vi.mock('vue-router', () => ({
  useRouter: () => ({
    back: vi.fn(),
  }),
}))

describe('SettingsView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('should render settings page', () => {
    const userStore = useUserStore()
    userStore.userInfo = {
      id: 1,
      username: 'testuser',
      displayName: 'Test User',
      role: 'member',
      isActive: true,
      avatarUrl: '',
    }

    const wrapper = mount(SettingsView, {
      global: {
        stubs: {
          RouterLink: true,
        },
      },
    })

    expect(wrapper.text()).toContain('个人设置')
  })

  it('should load user info on mount', async () => {
    const userStore = useUserStore()
    userStore.fetchUserInfo = vi.fn().mockResolvedValue({
      id: 1,
      username: 'testuser',
      displayName: 'Test User',
      role: 'member',
      isActive: true,
    })

    mount(SettingsView, {
      global: {
        stubs: {
          RouterLink: true,
        },
      },
    })

    await flushPromises()

    expect(userStore.fetchUserInfo).toHaveBeenCalled()
  })

  it('should have avatar section', () => {
    const userStore = useUserStore()
    userStore.userInfo = {
      id: 1,
      username: 'testuser',
      displayName: 'Test User',
      role: 'member',
      isActive: true,
      avatarUrl: 'https://example.com/avatar.jpg',
    }

    const wrapper = mount(SettingsView, {
      global: {
        stubs: {
          RouterLink: true,
        },
      },
    })

    expect(wrapper.find('.avatar-section').exists()).toBe(true)
  })

  it('should have upload button', () => {
    const userStore = useUserStore()
    userStore.userInfo = {
      id: 1,
      username: 'testuser',
      displayName: 'Test User',
      role: 'member',
      isActive: true,
      avatarUrl: '',
    }

    const wrapper = mount(SettingsView, {
      global: {
        stubs: {
          RouterLink: true,
        },
      },
    })

    expect(wrapper.text()).toContain('上传新头像')
  })

  it('should have back button', () => {
    const userStore = useUserStore()
    userStore.userInfo = {
      id: 1,
      username: 'testuser',
      displayName: 'Test User',
      role: 'member',
      isActive: true,
      avatarUrl: '',
    }

    const wrapper = mount(SettingsView, {
      global: {
        stubs: {
          RouterLink: true,
        },
      },
    })

    expect(wrapper.text()).toContain('返回')
  })

  it('should display user initial in avatar when no avatar url', () => {
    const userStore = useUserStore()
    userStore.userInfo = {
      id: 1,
      username: 'testuser',
      displayName: 'Test User',
      role: 'member',
      isActive: true,
      avatarUrl: '',
    }

    const wrapper = mount(SettingsView, {
      global: {
        stubs: {
          RouterLink: true,
        },
      },
    })

    // The avatar should show the first letter of displayName
    expect(wrapper.text()).toContain('T')
  })

  it('should handle fetch user info error', async () => {
    const userStore = useUserStore()
    userStore.fetchUserInfo = vi.fn().mockRejectedValue(new Error('Network error'))

    mount(SettingsView, {
      global: {
        stubs: {
          RouterLink: true,
        },
      },
    })

    await flushPromises()

    expect(userStore.fetchUserInfo).toHaveBeenCalled()
  })
})
