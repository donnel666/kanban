/**
 * 前端配置中心
 * 
 * 使用 Vite 环境变量实现多环境配置
 * - 开发环境：.env.development
 * - 生产环境：.env.production
 * - 本地覆盖：.env.local（不提交到版本控制）
 */

/**
 * 环境类型
 */
export type Environment = 'development' | 'production' | 'test'

/**
 * 应用配置接口
 */
export interface AppConfig {
  /** 环境 */
  env: Environment
  /** 是否为开发模式 */
  isDev: boolean
  /** 是否为生产模式 */
  isProd: boolean
  /** API 基础路径 */
  apiBaseUrl: string
  /** 应用名称 */
  appName: string
  /** 应用版本 */
  appVersion: string
  /** 请求超时时间（毫秒） */
  requestTimeout: number
  /** Token 存储键名 */
  tokenKey: string
  /** Token 过期时间键名 */
  tokenExpireKey: string
  /** 是否启用调试模式 */
  debug: boolean
}

/**
 * 获取环境变量（带类型转换）
 */
function getEnv<T = string>(
  key: string,
  defaultValue: T,
  transform?: (value: string) => T
): T {
  const value = import.meta.env[key]
  if (value === undefined || value === '') {
    return defaultValue
  }
  if (transform) {
    return transform(value)
  }
  return value as T
}

/**
 * 字符串转布尔值
 */
function toBoolean(value: string): boolean {
  return value === 'true' || value === '1'
}

/**
 * 字符串转数字
 */
function toNumber(value: string): number {
  return parseInt(value, 10)
}

/**
 * 获取当前环境
 */
function getEnvironment(): Environment {
  const mode = import.meta.env.MODE
  if (mode === 'production') return 'production'
  if (mode === 'test') return 'test'
  return 'development'
}

/**
 * 创建应用配置
 */
function createConfig(): AppConfig {
  const env = getEnvironment()
  const isDev = env === 'development'
  const isProd = env === 'production'

  return {
    env,
    isDev,
    isProd,
    apiBaseUrl: getEnv('VITE_API_BASE_URL', '/api'),
    appName: getEnv('VITE_APP_NAME', '看板系统'),
    appVersion: getEnv('VITE_APP_VERSION', '0.1.0'),
    requestTimeout: getEnv('VITE_REQUEST_TIMEOUT', 10000, toNumber),
    tokenKey: getEnv('VITE_TOKEN_KEY', 'token'),
    tokenExpireKey: getEnv('VITE_TOKEN_EXPIRE_KEY', 'token_expires_at'),
    debug: getEnv('VITE_DEBUG', isDev, toBoolean),
  }
}

/**
 * 应用配置实例（单例）
 */
export const config = createConfig()

/**
 * 导出配置的便捷访问
 */
export const {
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
} = config
