import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { getPermissions, type OwnedResources } from '@/api/auth'

// 全局角色类型
export type GlobalRole = 'system_admin' | 'admin' | 'member'

// 团队角色类型
export type TeamRole = 'team_admin' | 'member'

// 权限上下文
export interface PermissionContext {
  teamId?: number
  boardId?: number
  taskId?: number
}

export const usePermissionStore = defineStore('permission', () => {
  // 全局角色
  const globalRole = ref<GlobalRole>('member')

  // 团队角色映射 { team_id: role }（JSON 键为字符串，使用时自动转换）
  const teamRoles = ref<Record<string, string>>({})

  // 资源所有者列表
  const ownedResources = ref<OwnedResources>({
    teams: [],
    boards: [],
    tasks: [],
    subtasks: [],
  })

  // 是否已加载
  const loaded = ref(false)

  // 加载错误信息
  const loadError = ref<string | null>(null)

  // 计算属性：是否是系统管理员
  const isSystemAdmin = computed(() => globalRole.value === 'system_admin')

  // 计算属性：是否是管理员（系统管理员或普通管理员）
  const isAdmin = computed(() =>
    ['system_admin', 'admin'].includes(globalRole.value)
  )

  // 检查是否是团队管理员
  function canManageTeam(teamId: number): boolean {
    if (isAdmin.value) return true
    if (ownedResources.value.teams.includes(teamId)) return true
    return teamRoles.value[String(teamId)] === 'team_admin'
  }

  // 检查是否是团队所有者
  function isTeamOwner(teamId: number): boolean {
    return ownedResources.value.teams.includes(teamId)
  }

  // 检查是否是看板所有者
  function isBoardOwner(boardId: number): boolean {
    return ownedResources.value.boards.includes(boardId)
  }

  // 检查是否是任务所有者
  function isTaskOwner(taskId: number): boolean {
    return ownedResources.value.tasks.includes(taskId)
  }

  // 检查是否是子任务所有者
  function isSubtaskOwner(subtaskId: number): boolean {
    return ownedResources.value.subtasks?.includes(subtaskId) ?? false
  }

  // 检查是否可以管理看板
  function canManageBoard(boardId: number, teamId?: number): boolean {
    if (isAdmin.value) return true
    if (ownedResources.value.boards.includes(boardId)) return true
    if (teamId && canManageTeam(teamId)) return true
    return false
  }

  // 检查是否可以管理任务（权限冒泡：任务→看板→团队→全局）
  function canManageTask(taskId: number, boardId?: number, teamId?: number): boolean {
    if (isAdmin.value) return true
    if (ownedResources.value.tasks.includes(taskId)) return true
    // 看板管理权限（权限冒泡）
    if (boardId && canManageBoard(boardId, teamId)) return true
    // 团队管理员（权限冒泡）
    if (teamId && canManageTeam(teamId)) return true
    return false
  }

  // 通用权限检查
  // 安全原则：fail-closed，缺少必要 context 时默认拒绝
  function hasPermission(
    resource: string,
    action: string,
    context?: PermissionContext
  ): boolean {
    // 系统管理员拥有所有权限
    if (isSystemAdmin.value) return true

    // 根据资源类型检查权限
    switch (resource) {
      case 'team':
        // 缺少 teamId 时拒绝访问
        if (!context?.teamId) return false
        if (action === 'delete') {
          return isTeamOwner(context.teamId)
        }
        if (['update', 'manage'].includes(action)) {
          return canManageTeam(context.teamId)
        }
        // read 权限：团队成员即可
        if (action === 'read') {
          // 管理员或团队管理员可以读取
          if (isAdmin.value) return true
          // 团队成员可以读取
          return !!teamRoles.value[String(context.teamId)]
        }
        // 未知 action 默认拒绝
        return false
      case 'board':
        // 缺少 boardId 时拒绝访问
        if (!context?.boardId) return false
        if (['delete', 'update', 'manage'].includes(action)) {
          return canManageBoard(context.boardId, context.teamId)
        }
        // read 权限：有看板管理权限或者是团队成员即可
        if (action === 'read') {
          if (isAdmin.value) return true
          if (canManageBoard(context.boardId, context.teamId)) return true
          // 如果提供了 teamId，检查是否是团队成员
          if (context.teamId && teamRoles.value[String(context.teamId)]) return true
          return false
        }
        // 未知 action 默认拒绝
        return false
      case 'task':
        // 缺少 taskId 时拒绝访问
        if (!context?.taskId) return false
        if (['delete', 'update', 'manage'].includes(action)) {
          return canManageTask(context.taskId, context.boardId, context.teamId)
        }
        // read 权限：有任务管理权限或者是团队成员即可
        if (action === 'read') {
          if (isAdmin.value) return true
          if (canManageTask(context.taskId, context.boardId, context.teamId)) return true
          // 如果提供了 teamId，检查是否是团队成员
          if (context.teamId && teamRoles.value[String(context.teamId)]) return true
          return false
        }
        // 未知 action 默认拒绝
        return false
      case 'user':
        // 用户管理需要管理员权限
        return isAdmin.value
      default:
        // 未知资源类型默认拒绝
        return false
    }
  }

  // 获取权限数据
  async function fetchPermissions(): Promise<void> {
    try {
      loadError.value = null
      const res = await getPermissions()
      const data = res.data.data
      globalRole.value = data.globalRole as GlobalRole
      teamRoles.value = data.teamRoles
      ownedResources.value = data.ownedResources
      loaded.value = true
    } catch (error) {
      // 获取失败时重置权限数据但保留错误信息
      const errorMessage = error instanceof Error ? error.message : '获取权限数据失败'
      console.warn('获取权限数据失败:', error)
      globalRole.value = 'member'
      teamRoles.value = {}
      ownedResources.value = {
        teams: [],
        boards: [],
        tasks: [],
        subtasks: [],
      }
      loaded.value = false
      loadError.value = errorMessage
    }
  }

  // 重置权限数据
  function resetPermissions(): void {
    globalRole.value = 'member'
    teamRoles.value = {}
    ownedResources.value = {
      teams: [],
      boards: [],
      tasks: [],
      subtasks: [],
    }
    loaded.value = false
    loadError.value = null
  }

  return {
    globalRole,
    teamRoles,
    ownedResources,
    loaded,
    loadError,
    isSystemAdmin,
    isAdmin,
    canManageTeam,
    canManageBoard,
    canManageTask,
    isTeamOwner,
    isBoardOwner,
    isTaskOwner,
    isSubtaskOwner,
    hasPermission,
    fetchPermissions,
    resetPermissions,
  }
})
