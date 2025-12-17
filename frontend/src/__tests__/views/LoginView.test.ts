/**
 * LoginView测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '@/views/LoginView.vue'
import { tokenKey, tokenExpireKey } from '@/config'

// Mock API
vi.mock('@/api/auth', () => ({
  login: vi.fn(),
  getCurrentUser: vi.fn()
}))

// Mock naive-ui
vi.mock('naive-ui', () => ({
  useMessage: () => ({
    success: vi.fn(),
    error: vi.fn(),
    warning: vi.fn()
  }),
  NForm: {
    name: 'NForm',
    template: '<form @submit.prevent><slot /></form>'
  },
  NFormItem: {
    name: 'NFormItem',
    template: '<div class="form-item"><slot /></div>',
    props: ['label']
  },
  NInput: {
    name: 'NInput',
    template: '<input :value="value" @input="$emit(\'update:value\', $event.target.value)" :type="type" :placeholder="placeholder" />',
    props: ['value', 'type', 'placeholder', 'size']
  },
  NButton: {
    name: 'NButton',
    template: '<button :disabled="loading" @click="$emit(\'click\')"><slot /></button>',
    props: ['type', 'block', 'size', 'loading']
  },
  NCheckbox: {
    name: 'NCheckbox',
    template: '<input type="checkbox" :checked="checked" @change="$emit(\'update:checked\', $event.target.checked)" />',
    props: ['checked']
  },
  NIcon: {
    name: 'NIcon',
    template: '<span><slot /></span>',
    props: ['size', 'color']
  }
}))

import * as authApi from '@/api/auth'

describe('LoginView', () => {
  let router: any

  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    router = createRouter({
      history: createWebHistory(),
      routes: [
        { path: '/', name: 'Home', component: { template: '<div>Home</div>' } },
        { path: '/login', name: 'Login', component: LoginView }
      ]
    })
    vi.clearAllMocks()
    Object.defineProperty(global, 'crypto', {
      value: {
        getRandomValues: (arr: Uint8Array) => {
          for (let i = 0; i < arr.length; i += 1) {
            arr[i] = i + 1
          }
          return arr
        },
        subtle: {
          importKey: vi.fn(async () => ({})),
          encrypt: vi.fn(async (_algo, _key, data: ArrayBuffer) => data),
          decrypt: vi.fn(async (_algo, _key, data: ArrayBuffer) => data)
        }
      },
      configurable: true
    })
  })

  const createWrapper = () => {
    return mount(LoginView, {
      global: {
        plugins: [router],
        stubs: {
          NForm: true,
          NFormItem: true,
          NInput: true,
          NButton: true,
          NIcon: true
        }
      }
    })
  }

  describe('渲染', () => {
    it('显示登录标题', () => {
      const wrapper = createWrapper()
      expect(wrapper.text()).toContain('欢迎登录')
    })

    it('显示品牌名称', () => {
      const wrapper = createWrapper()
      expect(wrapper.text()).toContain('Kanban')
    })

    it('显示功能特性', () => {
      const wrapper = createWrapper()
      expect(wrapper.text()).toContain('可视化任务管理')
      expect(wrapper.text()).toContain('团队协作')
    })
  })

  describe('表单验证', () => {
    it('初始表单为空', () => {
      const wrapper = createWrapper()
      const vm = wrapper.vm as any
      expect(vm.formData.username).toBe('')
      expect(vm.formData.password).toBe('')
    })

    it('初始loading为false', () => {
      const wrapper = createWrapper()
      const vm = wrapper.vm as any
      expect(vm.loading).toBe(false)
    })
  })

  describe('登录逻辑', () => {
    it('空表单不发送请求', async () => {
      const wrapper = createWrapper()
      const vm = wrapper.vm as any
      
      await vm.handleLogin()
      
      expect(authApi.login).not.toHaveBeenCalled()
    })

    it('成功登录后保存token与过期时间', async () => {
      vi.mocked(authApi.login).mockResolvedValue({
        data: { code: 0, data: { access_token: 'test-token', token_type: 'bearer', expires_at: '2099-01-01T00:00:00.000Z' } }
      } as any)
      vi.mocked(authApi.getCurrentUser).mockResolvedValue({
        data: { 
          code: 0, 
          data: { 
            id: 1, 
            username: 'test', 
            display_name: '测试', 
            role: 'member', 
            is_active: true 
          } 
        }
      } as any)

      const wrapper = createWrapper()
      const vm = wrapper.vm as any
      vm.formData.username = 'test'
      vm.formData.password = 'password'

      await vm.handleLogin()
      await flushPromises()

      expect(localStorage.getItem(tokenKey)).toBe('test-token')
      expect(localStorage.getItem(tokenExpireKey)).toBe('2099-01-01T00:00:00.000Z')
    })

    it('登录失败显示错误', async () => {
      vi.mocked(authApi.login).mockRejectedValue({
        response: { data: { detail: '密码错误' } }
      })

      const wrapper = createWrapper()
      const vm = wrapper.vm as any
      vm.formData.username = 'test'
      vm.formData.password = 'wrong'

      await vm.handleLogin()
      await flushPromises()

      expect(vm.loading).toBe(false)
    })

    it('勾选保持登录会传递remember_me', async () => {
      vi.mocked(authApi.login).mockResolvedValue({
        data: { code: 0, data: { access_token: 'test-token', token_type: 'bearer', expires_at: '2099-01-01T00:00:00.000Z' } }
      } as any)
      vi.mocked(authApi.getCurrentUser).mockResolvedValue({
        data: { code: 0, data: { id: 1, username: 'test', display_name: '测试', role: 'member', is_active: true } }
      } as any)

      const wrapper = createWrapper()
      const vm = wrapper.vm as any
      vm.formData.username = 'test'
      vm.formData.password = 'password'
      vm.rememberMe = true

      await vm.handleLogin()
      await flushPromises()

      expect(authApi.login).toHaveBeenCalledWith(
        expect.objectContaining({ remember_me: true })
      )
    })

    it('勾选记住密码会写入加密凭证', async () => {
      vi.mocked(authApi.login).mockResolvedValue({
        data: { code: 0, data: { access_token: 'test-token', token_type: 'bearer', expires_at: '2099-01-01T00:00:00.000Z' } }
      } as any)
      vi.mocked(authApi.getCurrentUser).mockResolvedValue({
        data: { code: 0, data: { id: 1, username: 'test', display_name: '测试', role: 'member', is_active: true } }
      } as any)

      const wrapper = createWrapper()
      const vm = wrapper.vm as any
      vm.formData.username = 'test'
      vm.formData.password = 'password'
      vm.rememberPassword = true

      await vm.handleLogin()
      await flushPromises()

      expect(localStorage.getItem('kb_remember_credentials')).toBeTruthy()
    })
  })
})
