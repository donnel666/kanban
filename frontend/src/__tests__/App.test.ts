/**
 * App 根组件测试
 */
import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'

// Mock router
const useRouteMock = vi.hoisted(() => vi.fn())
vi.mock('vue-router', () => ({
  useRoute: useRouteMock
}))

vi.mock('@/layouts/DefaultLayout.vue', () => ({
  default: { template: '<div class="default-layout"><slot /></div>' }
}))

import App from '@/App.vue'

const mountApp = () => mount(App, {
  global: {
    stubs: {
      'router-view': { template: '<div class="router-view"></div>' },
      'n-config-provider': { template: '<div><slot /></div>', props: ['locale', 'dateLocale'] },
      'n-message-provider': { template: '<div><slot /></div>' },
      'n-dialog-provider': { template: '<div><slot /></div>' }
    }
  }
})

describe('App', () => {
  it('登录页不渲染默认布局', () => {
    useRouteMock.mockReturnValue({ name: 'Login' })
    const wrapper = mountApp()
    expect(wrapper.find('.default-layout').exists()).toBe(false)
    expect(wrapper.find('.router-view').exists()).toBe(true)
  })

  it('激活页不渲染默认布局', () => {
    useRouteMock.mockReturnValue({ name: 'Activate' })
    const wrapper = mountApp()
    expect(wrapper.find('.default-layout').exists()).toBe(false)
    expect(wrapper.find('.router-view').exists()).toBe(true)
  })

  it('非登录页和激活页渲染默认布局', () => {
    useRouteMock.mockReturnValue({ name: 'Home' })
    const wrapper = mountApp()
    expect(wrapper.find('.default-layout').exists()).toBe(true)
  })
})
