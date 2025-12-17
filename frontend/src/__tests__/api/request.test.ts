/**
 * Request模块测试
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { tokenKey, tokenExpireKey } from '@/config'

describe('Request模块', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.resetModules()
    const locationSetter = vi.fn()
    Object.defineProperty(window, 'location', {
      value: {
        pathname: '/',
        set href(val: string) {
          locationSetter(val)
        },
        get href() {
          return 'http://localhost/'
        }
      },
      writable: true
    })
    Object.defineProperty(window, 'localStorage', {
      value: {
        getItem: vi.fn().mockReturnValue(null),
        setItem: vi.fn(),
        removeItem: vi.fn()
      },
      writable: true
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('请求拦截器根据token写入头', async () => {
    window.localStorage.getItem = vi.fn((key: string) => {
      if (key === tokenKey) return 'test-token'
      return null
    }) as any
    const { default: request } = await import('@/api/request')
    const handler = request.interceptors.request.handlers[0].fulfilled!
    const cfg = await handler({ headers: {} } as any)
    expect(cfg.headers.Authorization).toBe('Bearer test-token')
  })

  it('请求拦截器错误直接抛出', async () => {
    // Mock console.error 以抑制预期的错误日志
    const errorSpy = vi.spyOn(console, 'error').mockImplementation(() => {})

    const { default: request } = await import('@/api/request')
    const rejectHandler = request.interceptors.request.handlers[0].rejected!
    await expect(rejectHandler(new Error('boom'))).rejects.toThrow('boom')

    // 验证 error 日志被调用
    expect(errorSpy).toHaveBeenCalledWith('请求错误：', expect.any(Error))
    errorSpy.mockRestore()
  })

  it('响应拦截器处理业务码与401', async () => {
    const { default: request } = await import('@/api/request')
    const successHandler = request.interceptors.response.handlers[0].fulfilled!

    const okResp = await successHandler({ data: { code: 0, message: 'ok', data: {} } } as any)
    expect(okResp.data.code).toBe(0)

    await expect(successHandler({ data: { code: 1, message: 'error', data: null } } as any)).rejects.toThrow()

    const errorHandler = request.interceptors.response.handlers[0].rejected!
    const err = { response: { status: 401, data: { detail: 'unauth' } }, message: '401' }
    await expect(errorHandler(err as any)).rejects.toBeDefined()
    expect(window.localStorage.removeItem).toHaveBeenCalledWith(tokenKey)
    expect(window.localStorage.removeItem).toHaveBeenCalledWith(tokenExpireKey)
  })
})
