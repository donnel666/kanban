import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { getCurrentUser } from '@/api/auth'
import { tokenKey, tokenExpireKey } from '@/config'
import { usePermissionStore } from '@/stores/permission'
import { useResourceStore } from '@/stores/resource'

// 默认24小时过期（毫秒）
const DEFAULT_EXPIRE_MS = 24 * 60 * 60 * 1000

// 用户角色
export type UserRole = 'system_admin' | 'admin' | 'member'

// 用户信息接口
export interface UserInfo {
  id: number
  username: string
  displayName: string
  role: UserRole
  isActive: boolean
  avatarUrl: string | null
}

export const useUserStore = defineStore('user', () => {
  // 用户信息
  const userInfo = ref<UserInfo | null>(null)

  // 计算属性：是否已登录
  const isLoggedIn = computed(() => !!getToken())

  // 计算属性：是否是管理员（包括系统管理员和普通管理员）
  const isAdmin = computed(() =>
    userInfo.value?.role === 'admin' || userInfo.value?.role === 'system_admin'
  )

  // 计算属性：是否是系统管理员
  const isSystemAdmin = computed(() => userInfo.value?.role === 'system_admin')

  // 获取Token
  function getToken(): string | null {
    const token = localStorage.getItem(tokenKey)
    const expiresAt = localStorage.getItem(tokenExpireKey)
    if (!token) {
      return null
    }
    if (expiresAt) {
      const expireTime = new Date(expiresAt).getTime()
      if (Number.isFinite(expireTime) && Date.now() >= expireTime) {
        clearToken()
        return null
      }
    }
    return token
  }

  // 设置Token
  function setToken(token: string, expiresAt?: string) {
    const expireValue =
      expiresAt ?? new Date(Date.now() + DEFAULT_EXPIRE_MS).toISOString()
    localStorage.setItem(tokenKey, token)
    localStorage.setItem(tokenExpireKey, expireValue)
  }

  // 清除Token
  function clearToken() {
    localStorage.removeItem(tokenKey)
    localStorage.removeItem(tokenExpireKey)
  }

  // 设置用户信息
  function setUserInfo(info: UserInfo | null) {
    userInfo.value = info
  }

  // 登出
  function logout() {
    clearToken()
    userInfo.value = null
    // 清除权限数据
    const permissionStore = usePermissionStore()
    permissionStore.resetPermissions()
    // 清除资源缓存
    const resourceStore = useResourceStore()
    resourceStore.clearCache()
  }

  // 获取当前用户信息（刷新页面后自动加载）
  async function fetchUserInfo(): Promise<UserInfo | null> {
    const token = getToken()
    if (!token) {
      return null
    }

    // 确保权限数据已加载
    const permissionStore = usePermissionStore()
    if (!permissionStore.loaded) {
      await permissionStore.fetchPermissions()
    }

    if (userInfo.value) {
      return userInfo.value
    }
    try {
      const res = await getCurrentUser()
      const userData = res.data.data
      const info: UserInfo = {
        id: userData.id,
        username: userData.username,
        displayName: userData.display_name,
        role: userData.role,
        isActive: userData.is_active,
        avatarUrl: userData.avatar_url,
      }
      setUserInfo(info)

      return info
    } catch {
      // token 失效时清除
      clearToken()
      return null
    }
  }

  return {
    userInfo,
    isLoggedIn,
    isAdmin,
    isSystemAdmin,
    getToken,
    setToken,
    clearToken,
    setUserInfo,
    logout,
    fetchUserInfo,
  }
})
