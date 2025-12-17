/// <reference types="vite/client" />

/**
 * Vite 环境变量类型声明
 */
interface ImportMetaEnv {
  /** 应用名称 */
  readonly VITE_APP_NAME: string
  /** 应用版本 */
  readonly VITE_APP_VERSION: string
  /** API 基础路径 */
  readonly VITE_API_BASE_URL: string
  /** 请求超时时间 */
  readonly VITE_REQUEST_TIMEOUT: string
  /** Token 存储键名 */
  readonly VITE_TOKEN_KEY: string
  /** 是否启用调试模式 */
  readonly VITE_DEBUG: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
