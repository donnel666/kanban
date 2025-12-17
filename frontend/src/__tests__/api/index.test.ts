/**
 * api入口测试
 */
import { describe, it, expect, vi } from 'vitest'

const getSpy = vi.hoisted(() => vi.fn().mockResolvedValue({ data: { code: 0, data: { status: 'ok' } } }))

vi.mock('@/api/request', () => ({
  default: { get: getSpy }
}))

import { getHealth } from '@/api'

describe('api/index', () => {
  it('调用健康检查接口', async () => {
    const res = await getHealth()
    expect(res).toBeDefined()
    expect(getSpy).toHaveBeenCalledWith('/health')
  })
})
