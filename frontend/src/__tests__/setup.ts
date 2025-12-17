/**
 * Vitest 全局 Setup 文件
 *
 * 用于配置全局 mock，减少测试文件中的重复代码
 *
 * 策略：
 * - 仅抑制 Vue 组件解析警告（不影响测试文件中的 vi.mock）
 * - 提供全局浏览器 API mock（localStorage, matchMedia 等）
 * - 测试文件中的 vi.mock('naive-ui') 优先级更高，不会被覆盖
 */
import { vi } from 'vitest'
import { config } from '@vue/test-utils'

// 抑制 Vue 组件解析警告（仅抑制 naive-ui 组件警告）
config.global.config.warnHandler = (msg, _vm, _trace) => {
  // 忽略 naive-ui 组件解析警告
  if (msg.includes('Failed to resolve component: n-')) {
    return
  }
  // 其他警告正常输出
  console.warn(msg)
}

// 全局 mock localStorage
const localStorageMock = (() => {
  let store: Record<string, string> = {}
  return {
    getItem: vi.fn((key: string) => store[key] ?? null),
    setItem: vi.fn((key: string, value: string) => { store[key] = value }),
    removeItem: vi.fn((key: string) => { delete store[key] }),
    clear: vi.fn(() => { store = {} }),
    get length() { return Object.keys(store).length },
    key: vi.fn((index: number) => Object.keys(store)[index] ?? null),
  }
})()

Object.defineProperty(window, 'localStorage', { value: localStorageMock })

// 全局 mock matchMedia
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: vi.fn().mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
})

// 全局 mock ResizeObserver
class ResizeObserverMock {
  observe = vi.fn()
  unobserve = vi.fn()
  disconnect = vi.fn()
}
Object.defineProperty(window, 'ResizeObserver', { value: ResizeObserverMock })

// 全局 mock IntersectionObserver
class IntersectionObserverMock {
  observe = vi.fn()
  unobserve = vi.fn()
  disconnect = vi.fn()
}
Object.defineProperty(window, 'IntersectionObserver', { value: IntersectionObserverMock })
