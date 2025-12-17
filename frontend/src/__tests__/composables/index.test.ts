import { describe, it, expect } from 'vitest'
import {
  useAsyncState,
  useLoading,
  useMultipleLoading,
  useErrorHandler,
  parseError,
  getErrorMessage,
} from '@/composables'

describe('composables index', () => {
  it('should export useAsyncState', () => {
    expect(useAsyncState).toBeDefined()
    expect(typeof useAsyncState).toBe('function')
  })

  it('should export useLoading', () => {
    expect(useLoading).toBeDefined()
    expect(typeof useLoading).toBe('function')
  })

  it('should export useMultipleLoading', () => {
    expect(useMultipleLoading).toBeDefined()
    expect(typeof useMultipleLoading).toBe('function')
  })

  it('should export useErrorHandler', () => {
    expect(useErrorHandler).toBeDefined()
    expect(typeof useErrorHandler).toBe('function')
  })

  it('should export parseError', () => {
    expect(parseError).toBeDefined()
    expect(typeof parseError).toBe('function')
  })

  it('should export getErrorMessage', () => {
    expect(getErrorMessage).toBeDefined()
    expect(typeof getErrorMessage).toBe('function')
  })
})
