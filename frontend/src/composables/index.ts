/**
 * 组合式函数模块
 */

export {
  useAsyncState,
  useLoading,
  useMultipleLoading,
  type AsyncState,
  type UseAsyncStateOptions,
} from './useAsyncState'

export {
  useErrorHandler,
  parseError,
  getErrorMessage,
  type AppError,
  type ErrorType,
  type UseErrorHandlerOptions,
} from './useErrorHandler'

export { usePasswordConfirm } from './usePasswordConfirm'
