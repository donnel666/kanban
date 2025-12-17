import { describe, it, expect } from 'vitest'
import {
  config,
  env,
  isDev,
  isProd,
  apiBaseUrl,
  appName,
  appVersion,
  requestTimeout,
  tokenKey,
  tokenExpireKey,
  debug,
} from '@/config'

describe('config', () => {
  describe('config object', () => {
    it('should have all required properties', () => {
      expect(config).toHaveProperty('env')
      expect(config).toHaveProperty('isDev')
      expect(config).toHaveProperty('isProd')
      expect(config).toHaveProperty('apiBaseUrl')
      expect(config).toHaveProperty('appName')
      expect(config).toHaveProperty('appVersion')
      expect(config).toHaveProperty('requestTimeout')
      expect(config).toHaveProperty('tokenKey')
      expect(config).toHaveProperty('tokenExpireKey')
      expect(config).toHaveProperty('debug')
    })

    it('should have valid environment', () => {
      expect(['development', 'production', 'test']).toContain(config.env)
    })

    it('should have consistent isDev and isProd', () => {
      if (config.env === 'development') {
        expect(config.isDev).toBe(true)
        expect(config.isProd).toBe(false)
      } else if (config.env === 'production') {
        expect(config.isDev).toBe(false)
        expect(config.isProd).toBe(true)
      }
    })

    it('should have valid apiBaseUrl', () => {
      expect(typeof config.apiBaseUrl).toBe('string')
      expect(config.apiBaseUrl.length).toBeGreaterThan(0)
    })

    it('should have valid appName', () => {
      expect(typeof config.appName).toBe('string')
      expect(config.appName.length).toBeGreaterThan(0)
    })

    it('should have valid appVersion', () => {
      expect(typeof config.appVersion).toBe('string')
    })

    it('should have valid requestTimeout', () => {
      expect(typeof config.requestTimeout).toBe('number')
      expect(config.requestTimeout).toBeGreaterThan(0)
    })

    it('should have valid tokenKey', () => {
      expect(typeof config.tokenKey).toBe('string')
      expect(config.tokenKey.length).toBeGreaterThan(0)
    })

    it('should have valid tokenExpireKey', () => {
      expect(typeof config.tokenExpireKey).toBe('string')
      expect(config.tokenExpireKey.length).toBeGreaterThan(0)
    })

    it('should have valid debug flag', () => {
      expect(typeof config.debug).toBe('boolean')
    })
  })

  describe('exported constants', () => {
    it('should export env', () => {
      expect(env).toBe(config.env)
    })

    it('should export isDev', () => {
      expect(isDev).toBe(config.isDev)
    })

    it('should export isProd', () => {
      expect(isProd).toBe(config.isProd)
    })

    it('should export apiBaseUrl', () => {
      expect(apiBaseUrl).toBe(config.apiBaseUrl)
    })

    it('should export appName', () => {
      expect(appName).toBe(config.appName)
    })

    it('should export appVersion', () => {
      expect(appVersion).toBe(config.appVersion)
    })

    it('should export requestTimeout', () => {
      expect(requestTimeout).toBe(config.requestTimeout)
    })

    it('should export tokenKey', () => {
      expect(tokenKey).toBe(config.tokenKey)
    })

    it('should export tokenExpireKey', () => {
      expect(tokenExpireKey).toBe(config.tokenExpireKey)
    })

    it('should export debug', () => {
      expect(debug).toBe(config.debug)
    })
  })

  describe('default values', () => {
    it('should have default apiBaseUrl', () => {
      // Default is /api
      expect(config.apiBaseUrl).toBeDefined()
    })

    it('should have default appName', () => {
      // Default is 看板系统
      expect(config.appName).toBeDefined()
    })

    it('should have default tokenKey', () => {
      // Default is token
      expect(config.tokenKey).toBe('token')
    })

    it('should have default tokenExpireKey', () => {
      // Default is token_expires_at
      expect(config.tokenExpireKey).toBe('token_expires_at')
    })
  })
})
