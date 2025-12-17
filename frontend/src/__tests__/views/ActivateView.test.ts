/**
 * ActivateView视图测试 - 全面覆盖
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

// Mock message functions
const mockWarning = vi.fn()
const mockSuccess = vi.fn()
const mockError = vi.fn()

// Mock naive-ui
vi.mock('naive-ui', () => ({
  NButton: {
    name: 'NButton',
    template: '<button :disabled="loading" @click="$emit(\'click\')"><slot /></button>',
    props: ['type', 'block', 'size', 'loading']
  },
  NInput: {
    name: 'NInput',
    template: '<input :value="value" @input="$emit(\'update:value\', $event.target.value)" :type="type" />',
    props: ['value', 'type', 'placeholder', 'size']
  },
  NForm: {
    name: 'NForm',
    template: '<form @submit.prevent><slot /></form>'
  },
  NFormItem: {
    name: 'NFormItem',
    template: '<div class="form-item"><slot /></div>',
    props: ['label']
  },
  NIcon: {
    name: 'NIcon',
    template: '<span><slot /></span>',
    props: ['size', 'color']
  },
  useMessage: () => ({
    warning: mockWarning,
    success: mockSuccess,
    error: mockError
  })
}))

// Mock vue-router
const mockPush = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: mockPush
  })
}))

// Mock API
vi.mock('@/api/system', () => ({
  activateSystem: vi.fn()
}))

vi.mock('@/api/auth', () => ({
  getCurrentUser: vi.fn()
}))

import ActivateView from '@/views/ActivateView.vue'
import * as systemApi from '@/api/system'
import * as authApi from '@/api/auth'

describe('ActivateView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('渲染', () => {
    it('渲染激活表单', () => {
      const wrapper = mount(ActivateView)
      expect(wrapper.text()).toContain('系统激活')
      expect(wrapper.text()).toContain('首次使用')
    })

    it('显示品牌信息', () => {
      const wrapper = mount(ActivateView)
      expect(wrapper.text()).toContain('Kanban')
      expect(wrapper.text()).toContain('企业级任务管理系统')
    })

    it('显示功能特性', () => {
      const wrapper = mount(ActivateView)
      expect(wrapper.text()).toContain('可视化任务管理')
      expect(wrapper.text()).toContain('团队协作')
      expect(wrapper.text()).toContain('拖拽式任务排序')
    })

    it('显示版权信息', () => {
      const wrapper = mount(ActivateView)
      expect(wrapper.text()).toContain('© 2025 Kanban')
    })
  })

  describe('表单初始状态', () => {
    it('表单字段初始为空', () => {
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      expect(vm.formData.username).toBe('')
      expect(vm.formData.password).toBe('')
      expect(vm.formData.confirmPassword).toBe('')
      expect(vm.formData.display_name).toBe('')
    })

    it('loading初始为false', () => {
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      expect(vm.loading).toBe(false)
    })
  })

  describe('表单验证', () => {
    it('空用户名显示警告', async () => {
      const wrapper = mount(ActivateView)
      
      await (wrapper.vm as any).handleActivate()
      
      expect(mockWarning).toHaveBeenCalledWith('请输入管理员用户名')
      expect(systemApi.activateSystem).not.toHaveBeenCalled()
    })

    it('用户名过短显示警告', async () => {
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      vm.formData.username = 'ab'  // 少于3个字符
      
      await vm.handleActivate()
      
      expect(mockWarning).toHaveBeenCalledWith('用户名长度至少3个字符')
      expect(systemApi.activateSystem).not.toHaveBeenCalled()
    })

    it('空密码显示警告', async () => {
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      vm.formData.username = 'admin'
      
      await vm.handleActivate()
      
      expect(mockWarning).toHaveBeenCalledWith('请输入密码')
      expect(systemApi.activateSystem).not.toHaveBeenCalled()
    })

    it('密码过短显示警告', async () => {
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      vm.formData.username = 'admin'
      vm.formData.password = '12345'  // 少于6个字符
      
      await vm.handleActivate()
      
      expect(mockWarning).toHaveBeenCalledWith('密码长度至少6个字符')
      expect(systemApi.activateSystem).not.toHaveBeenCalled()
    })

    it('密码不一致显示警告', async () => {
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      vm.formData.username = 'admin'
      vm.formData.password = 'password123'
      vm.formData.confirmPassword = 'different'
      
      await vm.handleActivate()
      
      expect(mockWarning).toHaveBeenCalledWith('两次输入的密码不一致')
      expect(systemApi.activateSystem).not.toHaveBeenCalled()
    })

    it('空显示名称显示警告', async () => {
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      vm.formData.username = 'admin'
      vm.formData.password = 'password123'
      vm.formData.confirmPassword = 'password123'
      
      await vm.handleActivate()
      
      expect(mockWarning).toHaveBeenCalledWith('请输入显示名称')
      expect(systemApi.activateSystem).not.toHaveBeenCalled()
    })
  })

  describe('激活逻辑', () => {
    const validFormData = {
      username: 'admin',
      password: 'password123',
      confirmPassword: 'password123',
      display_name: '管理员'
    }

    it('成功激活系统', async () => {
      vi.mocked(systemApi.activateSystem).mockResolvedValue({
        data: { code: 0, data: { access_token: 'test-token', token_type: 'bearer' } }
      } as any)
      
      vi.mocked(authApi.getCurrentUser).mockResolvedValue({
        data: { 
          code: 0, 
          data: { 
            id: 1, 
            username: 'admin', 
            display_name: '管理员',
            role: 'admin',
            is_active: true
          } 
        }
      } as any)
      
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      Object.assign(vm.formData, validFormData)
      
      await vm.handleActivate()
      await flushPromises()
      
      expect(systemApi.activateSystem).toHaveBeenCalledWith({
        username: 'admin',
        password: 'password123',
        display_name: '管理员'
      })
    })

    it('激活成功后保存token', async () => {
      vi.mocked(systemApi.activateSystem).mockResolvedValue({
        data: { code: 0, data: { access_token: 'test-token', token_type: 'bearer' } }
      } as any)
      
      vi.mocked(authApi.getCurrentUser).mockResolvedValue({
        data: { 
          code: 0, 
          data: { 
            id: 1, 
            username: 'admin', 
            display_name: '管理员',
            role: 'admin',
            is_active: true
          } 
        }
      } as any)
      
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      Object.assign(vm.formData, validFormData)
      
      await vm.handleActivate()
      await flushPromises()
      
      expect(mockSuccess).toHaveBeenCalledWith('系统激活成功')
      expect(mockPush).toHaveBeenCalledWith('/')
    })

    it('激活成功后获取用户信息', async () => {
      vi.mocked(systemApi.activateSystem).mockResolvedValue({
        data: { code: 0, data: { access_token: 'test-token', token_type: 'bearer' } }
      } as any)
      
      vi.mocked(authApi.getCurrentUser).mockResolvedValue({
        data: { 
          code: 0, 
          data: { 
            id: 1, 
            username: 'admin', 
            display_name: '管理员',
            role: 'admin',
            is_active: true
          } 
        }
      } as any)
      
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      Object.assign(vm.formData, validFormData)
      
      await vm.handleActivate()
      await flushPromises()
      
      expect(authApi.getCurrentUser).toHaveBeenCalled()
    })

    it('激活失败显示错误消息', async () => {
      vi.mocked(systemApi.activateSystem).mockRejectedValue({
        response: { data: { detail: '用户名已存在' } }
      })
      
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      Object.assign(vm.formData, validFormData)
      
      await vm.handleActivate()
      await flushPromises()
      
      expect(mockError).toHaveBeenCalledWith('用户名已存在')
    })

    it('激活失败使用默认错误消息', async () => {
      vi.mocked(systemApi.activateSystem).mockRejectedValue({})
      
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      Object.assign(vm.formData, validFormData)
      
      await vm.handleActivate()
      await flushPromises()
      
      expect(mockError).toHaveBeenCalledWith('激活失败')
    })

    it('激活失败使用error.message', async () => {
      vi.mocked(systemApi.activateSystem).mockRejectedValue({
        message: '网络连接失败'
      })
      
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      Object.assign(vm.formData, validFormData)
      
      await vm.handleActivate()
      await flushPromises()
      
      expect(mockError).toHaveBeenCalledWith('网络连接失败')
    })
  })

  describe('loading状态', () => {
    const validFormData = {
      username: 'admin',
      password: 'password123',
      confirmPassword: 'password123',
      display_name: '管理员'
    }

    it('激活过程中loading为true', async () => {
      // 使用延迟的Promise来测试loading状态
      let resolveActivate: Function
      vi.mocked(systemApi.activateSystem).mockImplementation(() => 
        new Promise((resolve) => { resolveActivate = resolve })
      )
      
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      Object.assign(vm.formData, validFormData)
      
      // 开始激活
      const activatePromise = vm.handleActivate()
      
      // 此时loading应该为true
      expect(vm.loading).toBe(true)
      
      // 完成激活
      resolveActivate!({
        data: { code: 0, data: { access_token: 'token', token_type: 'bearer' } }
      })
      
      vi.mocked(authApi.getCurrentUser).mockResolvedValue({
        data: { code: 0, data: { id: 1, username: 'admin', display_name: '管理员', role: 'admin', is_active: true } }
      } as any)
      
      await activatePromise
      await flushPromises()
      
      // 完成后loading应该为false
      expect(vm.loading).toBe(false)
    })

    it('激活失败后loading恢复为false', async () => {
      vi.mocked(systemApi.activateSystem).mockRejectedValue(new Error('失败'))
      
      const wrapper = mount(ActivateView)
      const vm = wrapper.vm as any
      Object.assign(vm.formData, validFormData)
      
      await vm.handleActivate()
      await flushPromises()
      
      expect(vm.loading).toBe(false)
    })
  })
})
