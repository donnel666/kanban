import { describe, it, expect, vi, beforeEach } from 'vitest'
import { useAsyncState, useLoading, useMultipleLoading } from '@/composables/useAsyncState'
import { nextTick } from 'vue'

describe('useAsyncState', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('basic functionality', () => {
    it('should initialize with default values', () => {
      const { data, loading, error, ready } = useAsyncState(async () => 'test')

      expect(data.value).toBeNull()
      expect(loading.value).toBe(false)
      expect(error.value).toBeNull()
      expect(ready.value).toBe(false)
    })

    it('should initialize with custom initial data', () => {
      const { data } = useAsyncState(async () => 'test', {
        initialData: 'initial',
      })

      expect(data.value).toBe('initial')
    })

    it('should execute async function and update state', async () => {
      const { data, loading, ready, execute } = useAsyncState(async () => 'result')

      const promise = execute()
      expect(loading.value).toBe(true)

      await promise
      expect(data.value).toBe('result')
      expect(loading.value).toBe(false)
      expect(ready.value).toBe(true)
    })

    it('should handle errors', async () => {
      const { error, loading, execute } = useAsyncState(async () => {
        throw new Error('Test error')
      })

      await execute()

      expect(error.value).not.toBeNull()
      expect(error.value?.message).toBe('Test error')
      expect(loading.value).toBe(false)
    })

    it('should handle non-Error throws', async () => {
      const { error, execute } = useAsyncState(async () => {
        throw 'String error'
      })

      await execute()

      expect(error.value?.message).toBe('String error')
    })

    it('should call onSuccess callback', async () => {
      const onSuccess = vi.fn()
      const { execute } = useAsyncState(async () => 'result', { onSuccess })

      await execute()

      expect(onSuccess).toHaveBeenCalledWith('result')
    })

    it('should call onError callback', async () => {
      const onError = vi.fn()
      const { execute } = useAsyncState(async () => {
        throw new Error('Test error')
      }, { onError })

      await execute()

      expect(onError).toHaveBeenCalled()
    })
  })

  describe('immediate execution', () => {
    it('should execute immediately when immediate is true', async () => {
      const asyncFn = vi.fn().mockResolvedValue('result')
      useAsyncState(asyncFn, { immediate: true })

      await nextTick()
      expect(asyncFn).toHaveBeenCalled()
    })

    it('should execute immediately with args when immediateArgs is provided', async () => {
      const asyncFn = vi.fn().mockResolvedValue('result')
      useAsyncState(asyncFn, { immediateArgs: ['arg1', 'arg2'] as [string, string] })

      await nextTick()
      expect(asyncFn).toHaveBeenCalledWith('arg1', 'arg2')
    })

    it('should warn when immediate is true but function requires args', async () => {
      const consoleSpy = vi.spyOn(console, 'warn').mockImplementation(() => {})
      const asyncFn = vi.fn((arg: string) => Promise.resolve(arg))

      useAsyncState(asyncFn, { immediate: true })

      await nextTick()
      expect(consoleSpy).toHaveBeenCalled()
      consoleSpy.mockRestore()
    })
  })

  describe('reset and setData', () => {
    it('should reset state to initial values', async () => {
      const { data, ready, execute, reset } = useAsyncState(async () => 'result', {
        initialData: 'initial',
      })

      await execute()
      expect(data.value).toBe('result')
      expect(ready.value).toBe(true)

      reset()
      expect(data.value).toBe('initial')
      expect(ready.value).toBe(false)
    })

    it('should set data without loading state', () => {
      const { data, ready, setData } = useAsyncState(async () => 'result')

      setData('manual data')

      expect(data.value).toBe('manual data')
      expect(ready.value).toBe(true)
    })
  })

  describe('shallow option', () => {
    it('should use shallowRef when shallow is true', () => {
      const { data } = useAsyncState(async () => ({ nested: 'value' }), {
        shallow: true,
        initialData: { nested: 'initial' },
      })

      expect(data.value).toEqual({ nested: 'initial' })
    })
  })

  describe('with parameters', () => {
    it('should pass parameters to async function', async () => {
      const asyncFn = vi.fn((a: number, b: string) => Promise.resolve(`${a}-${b}`))
      const { execute } = useAsyncState(asyncFn)

      await execute(1, 'test')

      expect(asyncFn).toHaveBeenCalledWith(1, 'test')
    })
  })
})

describe('useLoading', () => {
  it('should initialize with default value', () => {
    const { loading } = useLoading()
    expect(loading.value).toBe(false)
  })

  it('should initialize with custom value', () => {
    const { loading } = useLoading(true)
    expect(loading.value).toBe(true)
  })

  it('should start and stop loading', () => {
    const { loading, start, stop } = useLoading()

    start()
    expect(loading.value).toBe(true)

    stop()
    expect(loading.value).toBe(false)
  })

  it('should wrap async function', async () => {
    const { loading, wrap } = useLoading()

    let resolvePromise: (value: string) => void
    const promise = new Promise<string>(resolve => {
      resolvePromise = resolve
    })

    const wrappedPromise = wrap(() => promise)
    expect(loading.value).toBe(true)

    resolvePromise!('result')
    const result = await wrappedPromise

    expect(result).toBe('result')
    expect(loading.value).toBe(false)
  })

  it('should stop loading even on error', async () => {
    const { loading, wrap } = useLoading()

    try {
      await wrap(async () => {
        throw new Error('Test error')
      })
    } catch {
      // Expected
    }

    expect(loading.value).toBe(false)
  })
})

describe('useMultipleLoading', () => {
  it('should initialize with multiple keys', () => {
    const { isLoading } = useMultipleLoading('save', 'delete', 'load')

    expect(isLoading('save')).toBe(false)
    expect(isLoading('delete')).toBe(false)
    expect(isLoading('load')).toBe(false)
  })

  it('should set loading state for specific key', () => {
    const { isLoading, setLoading } = useMultipleLoading('save', 'delete')

    setLoading('save', true)
    expect(isLoading('save')).toBe(true)
    expect(isLoading('delete')).toBe(false)
  })

  it('should return false for unknown key', () => {
    const { isLoading } = useMultipleLoading('save')
    expect(isLoading('unknown')).toBe(false)
  })

  it('should not throw when setting unknown key', () => {
    const { setLoading } = useMultipleLoading('save')
    expect(() => setLoading('unknown', true)).not.toThrow()
  })

  it('should check if any is loading', () => {
    const { isAnyLoading, setLoading } = useMultipleLoading('save', 'delete')

    expect(isAnyLoading()).toBe(false)

    setLoading('save', true)
    expect(isAnyLoading()).toBe(true)

    setLoading('save', false)
    expect(isAnyLoading()).toBe(false)
  })

  it('should wrap async function for specific key', async () => {
    const { isLoading, wrap } = useMultipleLoading('save', 'delete')

    let resolvePromise: (value: string) => void
    const promise = new Promise<string>(resolve => {
      resolvePromise = resolve
    })

    const wrappedPromise = wrap('save', () => promise)
    expect(isLoading('save')).toBe(true)
    expect(isLoading('delete')).toBe(false)

    resolvePromise!('result')
    await wrappedPromise

    expect(isLoading('save')).toBe(false)
  })

  it('should stop loading on error', async () => {
    const { isLoading, wrap } = useMultipleLoading('save')

    try {
      await wrap('save', async () => {
        throw new Error('Test error')
      })
    } catch {
      // Expected
    }

    expect(isLoading('save')).toBe(false)
  })
})
