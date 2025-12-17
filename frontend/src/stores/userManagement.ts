import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import {
  type User,
  type PaginationMeta,
  type CreateUserParams,
  type UpdateUserParams,
  getUsers,
  createUser,
  updateUser,
  updateUserStatus,
  resetUserPassword,
} from '@/api/userManagement'
import { useAsyncState, useErrorHandler } from '@/composables'

export const useUserManagementStore = defineStore('userManagement', () => {
  // 使用统一错误处理（用于列表加载）
  const { handleError } = useErrorHandler()

  // 用户列表
  const users = ref<User[]>([])

  // 分页信息
  const pagination = ref<PaginationMeta>({
    page: 1,
    page_size: 20,
    total: 0,
    total_pages: 1
  })

  // 使用 useAsyncState 管理列表加载状态
  const listState = useAsyncState(
    async (page: number, pageSize: number, keyword: string) => {
      const res = await getUsers(page, pageSize, keyword)
      users.value = res.data.data.items
      pagination.value = res.data.data.meta
      searchKeyword.value = keyword
      return res.data.data
    },
    { onError: handleError }
  )

  // 兼容旧的 loading 属性
  const loading = computed(() => listState.loading.value)

  // 搜索关键词
  const searchKeyword = ref('')

  // 获取用户列表
  async function fetchUsers(page = 1, pageSize = 20, keyword = '') {
    return listState.execute(page, pageSize, keyword)
  }

  // 刷新当前页
  async function refreshCurrentPage() {
    return fetchUsers(pagination.value.page, pagination.value.page_size, searchKeyword.value)
  }

  // 创建用户
  async function addUser(params: CreateUserParams): Promise<User> {
    // 直接调用API，错误由调用方处理
    const res = await createUser(params)
    // 刷新列表
    await refreshCurrentPage()
    return res.data.data
  }

  // 更新用户
  async function editUser(userId: number, params: UpdateUserParams): Promise<User> {
    const res = await updateUser(userId, params)
    // 更新本地状态
    const index = users.value.findIndex(u => u.id === userId)
    if (index !== -1) {
      users.value[index] = res.data.data
    }
    return res.data.data
  }

  // 切换用户状态（禁用/启用）
  async function toggleUserStatus(userId: number, isActive: boolean): Promise<User> {
    const res = await updateUserStatus(userId, { is_active: isActive })
    // 更新本地状态
    const index = users.value.findIndex(u => u.id === userId)
    if (index !== -1) {
      users.value[index] = res.data.data
    }
    return res.data.data
  }

  // 重置用户密码
  async function resetPassword(userId: number, newPassword: string): Promise<void> {
    await resetUserPassword(userId, { password: newPassword })
  }

  return {
    users,
    pagination,
    loading,
    searchKeyword,
    fetchUsers,
    refreshCurrentPage,
    addUser,
    editUser,
    toggleUserStatus,
    resetPassword
  }
})
