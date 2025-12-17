/**
 * 异步状态管理组合式函数
 * 封装 loading/error/data 三态，简化异步操作处理
 */

import { ref, type Ref, shallowRef } from 'vue'

/**
 * 异步状态类型
 */
export interface AsyncState<T> {
  /** 数据 */
  data: Ref<T>
  /** 是否加载中 */
  loading: Ref<boolean>
  /** 错误信息 */
  error: Ref<Error | null>
  /** 是否准备就绪（已加载过且无错误） */
  ready: Ref<boolean>
}

/**
 * 无参函数的异步操作选项
 */
export interface UseAsyncStateOptionsNoArgs<T> {
  /** 初始数据 */
  initialData?: T
  /** 是否立即执行（仅适用于无参数函数） */
  immediate?: boolean
  /** 是否使用浅响应（适用于大型对象） */
  shallow?: boolean
  /** 错误处理回调 */
  onError?: (error: Error) => void
  /** 成功处理回调 */
  onSuccess?: (data: T) => void
}

/**
 * 有参函数的异步操作选项
 */
export interface UseAsyncStateOptionsWithArgs<T, P extends unknown[]> {
  /** 初始数据 */
  initialData?: T
  /** 立即执行时传入的参数（如果函数需要参数，必须使用此选项） */
  immediateArgs: P
  /** 是否使用浅响应（适用于大型对象） */
  shallow?: boolean
  /** 错误处理回调 */
  onError?: (error: Error) => void
  /** 成功处理回调 */
  onSuccess?: (data: T) => void
}

/**
 * 异步操作选项（联合类型，用于内部处理）
 */
export type UseAsyncStateOptions<T, P extends unknown[] = []> =
  | UseAsyncStateOptionsNoArgs<T>
  | UseAsyncStateOptionsWithArgs<T, P>

/**
 * 创建异步状态管理
 * @param asyncFn 异步函数
 * @param options 配置选项
 */
export function useAsyncState<T, P extends unknown[] = []>(
  asyncFn: (...args: P) => Promise<T>,
  options: UseAsyncStateOptions<T, P> = {}
) {
  // 解析选项（处理联合类型）
  const initialData = options.initialData ?? (null as T)
  const shallow = options.shallow ?? false
  const onError = options.onError
  const onSuccess = options.onSuccess
  const immediate = 'immediate' in options ? options.immediate : false
  const immediateArgs = 'immediateArgs' in options ? options.immediateArgs : undefined

  // 使用 shallowRef 或 ref 根据配置
  const data = shallow
    ? shallowRef<T>(initialData)
    : ref<T>(initialData) as Ref<T>

  const loading = ref(false)
  const error = ref<Error | null>(null)
  const ready = ref(false)

  /**
   * 执行异步操作
   */
  async function execute(...args: P): Promise<T | null> {
    loading.value = true
    error.value = null

    try {
      const result = await asyncFn(...args)
      data.value = result
      ready.value = true
      onSuccess?.(result)
      return result
    } catch (e) {
      const err = e instanceof Error ? e : new Error(String(e))
      error.value = err
      onError?.(err)
      return null
    } finally {
      loading.value = false
    }
  }

  /**
   * 重置状态
   */
  function reset() {
    data.value = initialData
    loading.value = false
    error.value = null
    ready.value = false
  }

  /**
   * 设置数据（不触发加载状态）
   */
  function setData(newData: T) {
    data.value = newData
    ready.value = true
  }

  // 立即执行
  if (immediateArgs !== undefined) {
    // 有明确参数时执行
    execute(...immediateArgs)
  } else if (immediate) {
    // immediate=true 且无参数时，假设函数不需要参数
    // 检查函数是否需要参数
    if (asyncFn.length > 0) {
      console.warn(
        '[useAsyncState] 函数需要参数但使用了 immediate=true。' +
        '请改用 immediateArgs 传递参数，或确保函数参数都有默认值。'
      )
    }
    execute(...([] as unknown as P))
  }

  return {
    data,
    loading,
    error,
    ready,
    execute,
    reset,
    setData,
  }
}

/**
 * 创建简单的加载状态
 */
export function useLoading(initialValue = false) {
  const loading = ref(initialValue)

  function start() {
    loading.value = true
  }

  function stop() {
    loading.value = false
  }

  async function wrap<T>(fn: () => Promise<T>): Promise<T> {
    start()
    try {
      return await fn()
    } finally {
      stop()
    }
  }

  return {
    loading,
    start,
    stop,
    wrap,
  }
}

/**
 * 创建多个加载状态的组合
 */
export function useMultipleLoading(...keys: string[]) {
  const states = new Map<string, Ref<boolean>>()

  keys.forEach(key => {
    states.set(key, ref(false))
  })

  function isLoading(key: string): boolean {
    return states.get(key)?.value ?? false
  }

  function setLoading(key: string, value: boolean) {
    const state = states.get(key)
    if (state) {
      state.value = value
    }
  }

  function isAnyLoading(): boolean {
    return Array.from(states.values()).some(s => s.value)
  }

  async function wrap<T>(key: string, fn: () => Promise<T>): Promise<T> {
    setLoading(key, true)
    try {
      return await fn()
    } finally {
      setLoading(key, false)
    }
  }

  return {
    states,
    isLoading,
    setLoading,
    isAnyLoading,
    wrap,
  }
}
