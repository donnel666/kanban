/**
 * stores入口测试
 */
import { describe, it, expect } from 'vitest'

describe('stores/index', () => {
  it('导出pinia实例', async () => {
    const mod = await import('@/stores')
    expect(mod.default).toBeDefined()
  })
})
