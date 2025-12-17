/**
 * 权限Store测试
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { usePermissionStore } from '@/stores/permission'

// Mock API
vi.mock('@/api/auth', () => ({
  getPermissions: vi.fn(),
}))

describe('usePermissionStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('初始状态', () => {
    it('初始角色为member', () => {
      const store = usePermissionStore()
      expect(store.globalRole).toBe('member')
    })

    it('初始时loaded为false', () => {
      const store = usePermissionStore()
      expect(store.loaded).toBe(false)
    })

    it('初始时loadError为null', () => {
      const store = usePermissionStore()
      expect(store.loadError).toBeNull()
    })

    it('初始时isSystemAdmin为false', () => {
      const store = usePermissionStore()
      expect(store.isSystemAdmin).toBe(false)
    })

    it('初始时isAdmin为false', () => {
      const store = usePermissionStore()
      expect(store.isAdmin).toBe(false)
    })

    it('初始时ownedResources为空', () => {
      const store = usePermissionStore()
      expect(store.ownedResources).toEqual({
        teams: [],
        boards: [],
        tasks: [],
        subtasks: [],
      })
    })
  })

  describe('角色计算属性', () => {
    it('system_admin角色时isSystemAdmin为true', () => {
      const store = usePermissionStore()
      store.globalRole = 'system_admin'
      expect(store.isSystemAdmin).toBe(true)
      expect(store.isAdmin).toBe(true)
    })

    it('admin角色时isAdmin为true但isSystemAdmin为false', () => {
      const store = usePermissionStore()
      store.globalRole = 'admin'
      expect(store.isSystemAdmin).toBe(false)
      expect(store.isAdmin).toBe(true)
    })

    it('member角色时isAdmin和isSystemAdmin都为false', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      expect(store.isSystemAdmin).toBe(false)
      expect(store.isAdmin).toBe(false)
    })
  })

  describe('canManageTeam', () => {
    it('系统管理员可以管理任何团队', () => {
      const store = usePermissionStore()
      store.globalRole = 'system_admin'
      expect(store.canManageTeam(1)).toBe(true)
      expect(store.canManageTeam(999)).toBe(true)
    })

    it('普通管理员可以管理任何团队', () => {
      const store = usePermissionStore()
      store.globalRole = 'admin'
      expect(store.canManageTeam(1)).toBe(true)
      expect(store.canManageTeam(999)).toBe(true)
    })

    it('团队所有者可以管理自己的团队', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [1, 2], boards: [], tasks: [], subtasks: [] }
      expect(store.canManageTeam(1)).toBe(true)
      expect(store.canManageTeam(2)).toBe(true)
      expect(store.canManageTeam(3)).toBe(false)
    })

    it('团队管理员可以管理团队', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.teamRoles = { '1': 'team_admin', '2': 'member' }
      expect(store.canManageTeam(1)).toBe(true)
      expect(store.canManageTeam(2)).toBe(false)
    })

    it('普通成员无法管理团队', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      expect(store.canManageTeam(1)).toBe(false)
    })
  })

  describe('canManageBoard', () => {
    it('系统管理员可以管理任何看板', () => {
      const store = usePermissionStore()
      store.globalRole = 'system_admin'
      expect(store.canManageBoard(1)).toBe(true)
    })

    it('普通管理员可以管理任何看板', () => {
      const store = usePermissionStore()
      store.globalRole = 'admin'
      expect(store.canManageBoard(1)).toBe(true)
    })

    it('看板所有者可以管理自己的看板', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [], boards: [1, 2], tasks: [], subtasks: [] }
      expect(store.canManageBoard(1)).toBe(true)
      expect(store.canManageBoard(3)).toBe(false)
    })

    it('团队管理员可以管理团队内的看板', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.teamRoles = { '1': 'team_admin' }
      expect(store.canManageBoard(100, 1)).toBe(true)
      expect(store.canManageBoard(100, 2)).toBe(false)
    })
  })

  describe('canManageTask', () => {
    it('系统管理员可以管理任何任务', () => {
      const store = usePermissionStore()
      store.globalRole = 'system_admin'
      expect(store.canManageTask(1)).toBe(true)
    })

    it('普通管理员可以管理任何任务', () => {
      const store = usePermissionStore()
      store.globalRole = 'admin'
      expect(store.canManageTask(1)).toBe(true)
    })

    it('任务所有者可以管理自己的任务', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [], boards: [], tasks: [1, 2], subtasks: [] }
      expect(store.canManageTask(1)).toBe(true)
      expect(store.canManageTask(3)).toBe(false)
    })

    it('看板管理权限冒泡到任务', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [], boards: [10], tasks: [], subtasks: [] }
      // 拥有看板10的权限，应该可以管理该看板下的任务
      expect(store.canManageTask(1, 10)).toBe(true)
      expect(store.canManageTask(1, 20)).toBe(false)
    })

    it('团队管理权限冒泡到任务', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.teamRoles = { '1': 'team_admin' }
      // 团队1的管理员可以管理团队1下的任务
      expect(store.canManageTask(1, undefined, 1)).toBe(true)
      expect(store.canManageTask(1, undefined, 2)).toBe(false)
    })
  })

  describe('isTeamOwner/isBoardOwner/isTaskOwner', () => {
    it('正确判断团队所有者', () => {
      const store = usePermissionStore()
      store.ownedResources = { teams: [1], boards: [], tasks: [], subtasks: [] }
      expect(store.isTeamOwner(1)).toBe(true)
      expect(store.isTeamOwner(2)).toBe(false)
    })

    it('正确判断看板所有者', () => {
      const store = usePermissionStore()
      store.ownedResources = { teams: [], boards: [1], tasks: [], subtasks: [] }
      expect(store.isBoardOwner(1)).toBe(true)
      expect(store.isBoardOwner(2)).toBe(false)
    })

    it('正确判断任务所有者', () => {
      const store = usePermissionStore()
      store.ownedResources = { teams: [], boards: [], tasks: [1], subtasks: [] }
      expect(store.isTaskOwner(1)).toBe(true)
      expect(store.isTaskOwner(2)).toBe(false)
    })

    it('正确判断子任务所有者', () => {
      const store = usePermissionStore()
      store.ownedResources = { teams: [], boards: [], tasks: [], subtasks: [1] }
      expect(store.isSubtaskOwner(1)).toBe(true)
      expect(store.isSubtaskOwner(2)).toBe(false)
    })
  })

  describe('hasPermission', () => {
    it('系统管理员拥有所有权限', () => {
      const store = usePermissionStore()
      store.globalRole = 'system_admin'
      expect(store.hasPermission('team', 'delete', { teamId: 1 })).toBe(true)
      expect(store.hasPermission('board', 'manage', { boardId: 1 })).toBe(true)
      expect(store.hasPermission('task', 'update', { taskId: 1 })).toBe(true)
      expect(store.hasPermission('user', 'manage')).toBe(true)
    })

    it('team delete需要团队所有者权限', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [1], boards: [], tasks: [], subtasks: [] }
      expect(store.hasPermission('team', 'delete', { teamId: 1 })).toBe(true)
      expect(store.hasPermission('team', 'delete', { teamId: 2 })).toBe(false)
    })

    it('team update需要团队管理员权限', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.teamRoles = { '1': 'team_admin' }
      expect(store.hasPermission('team', 'update', { teamId: 1 })).toBe(true)
      expect(store.hasPermission('team', 'update', { teamId: 2 })).toBe(false)
    })

    it('board manage需要看板管理权限', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [], boards: [1], tasks: [], subtasks: [] }
      expect(store.hasPermission('board', 'manage', { boardId: 1 })).toBe(true)
      expect(store.hasPermission('board', 'manage', { boardId: 2 })).toBe(false)
    })

    it('task manage支持权限冒泡（通过boardId）', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [], boards: [10], tasks: [], subtasks: [] }
      // 拥有看板10的权限，可以管理看板10下的任务1
      expect(store.hasPermission('task', 'manage', { taskId: 1, boardId: 10 })).toBe(true)
      expect(store.hasPermission('task', 'manage', { taskId: 1, boardId: 20 })).toBe(false)
    })

    it('task manage支持权限冒泡（通过teamId）', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.teamRoles = { '1': 'team_admin' }
      // 团队1的管理员可以管理团队1下的任务
      expect(store.hasPermission('task', 'manage', { taskId: 1, teamId: 1 })).toBe(true)
      expect(store.hasPermission('task', 'manage', { taskId: 1, teamId: 2 })).toBe(false)
    })

    it('user管理需要管理员权限', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      expect(store.hasPermission('user', 'manage')).toBe(false)

      store.globalRole = 'admin'
      expect(store.hasPermission('user', 'manage')).toBe(true)
    })

    // fail-closed 安全测试
    it('缺少teamId时team权限检查返回false', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.teamRoles = { '1': 'team_admin' }
      // 缺少 context
      expect(store.hasPermission('team', 'update')).toBe(false)
      // context 为空对象
      expect(store.hasPermission('team', 'update', {})).toBe(false)
      // 有 teamId 时正常工作
      expect(store.hasPermission('team', 'update', { teamId: 1 })).toBe(true)
    })

    it('缺少boardId时board权限检查返回false', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [], boards: [1], tasks: [], subtasks: [] }
      // 缺少 context
      expect(store.hasPermission('board', 'manage')).toBe(false)
      // context 为空对象
      expect(store.hasPermission('board', 'manage', {})).toBe(false)
      // 有 boardId 时正常工作
      expect(store.hasPermission('board', 'manage', { boardId: 1 })).toBe(true)
    })

    it('缺少taskId时task权限检查返回false', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [], boards: [], tasks: [1], subtasks: [] }
      // 缺少 context
      expect(store.hasPermission('task', 'update')).toBe(false)
      // context 为空对象
      expect(store.hasPermission('task', 'update', {})).toBe(false)
      // 有 taskId 时正常工作
      expect(store.hasPermission('task', 'update', { taskId: 1 })).toBe(true)
    })

    it('未知资源类型返回false', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      expect(store.hasPermission('unknown', 'read')).toBe(false)
      expect(store.hasPermission('invalid', 'write', { teamId: 1 })).toBe(false)
    })

    it('未知action返回false', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.teamRoles = { '1': 'team_admin' }
      // team 资源的未知 action
      expect(store.hasPermission('team', 'unknown_action', { teamId: 1 })).toBe(false)
      // board 资源的未知 action
      expect(store.hasPermission('board', 'unknown_action', { boardId: 1 })).toBe(false)
      // task 资源的未知 action
      expect(store.hasPermission('task', 'view', { taskId: 1 })).toBe(false)
    })

    // read 权限测试
    it('团队成员可以读取团队', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.teamRoles = { '1': 'member', '2': 'team_admin' }
      // 团队成员可以读取
      expect(store.hasPermission('team', 'read', { teamId: 1 })).toBe(true)
      // 团队管理员也可以读取
      expect(store.hasPermission('team', 'read', { teamId: 2 })).toBe(true)
      // 不是成员的团队不能读取
      expect(store.hasPermission('team', 'read', { teamId: 3 })).toBe(false)
    })

    it('管理员可以读取任何团队', () => {
      const store = usePermissionStore()
      store.globalRole = 'admin'
      expect(store.hasPermission('team', 'read', { teamId: 999 })).toBe(true)
    })

    it('看板读取权限支持团队成员', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.teamRoles = { '1': 'member' }
      // 提供 teamId 时，团队成员可以读取
      expect(store.hasPermission('board', 'read', { boardId: 100, teamId: 1 })).toBe(true)
      // 不是团队成员时无法读取
      expect(store.hasPermission('board', 'read', { boardId: 100, teamId: 2 })).toBe(false)
    })

    it('看板所有者可以读取看板', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [], boards: [100], tasks: [], subtasks: [] }
      expect(store.hasPermission('board', 'read', { boardId: 100 })).toBe(true)
      expect(store.hasPermission('board', 'read', { boardId: 200 })).toBe(false)
    })

    it('任务读取权限支持团队成员', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.teamRoles = { '1': 'member' }
      // 提供 teamId 时，团队成员可以读取
      expect(store.hasPermission('task', 'read', { taskId: 100, teamId: 1 })).toBe(true)
      // 不是团队成员时无法读取
      expect(store.hasPermission('task', 'read', { taskId: 100, teamId: 2 })).toBe(false)
    })

    it('任务所有者可以读取任务', () => {
      const store = usePermissionStore()
      store.globalRole = 'member'
      store.ownedResources = { teams: [], boards: [], tasks: [100], subtasks: [] }
      expect(store.hasPermission('task', 'read', { taskId: 100 })).toBe(true)
      expect(store.hasPermission('task', 'read', { taskId: 200 })).toBe(false)
    })
  })

  describe('resetPermissions', () => {
    it('重置所有权限数据', () => {
      const store = usePermissionStore()
      store.globalRole = 'admin'
      store.teamRoles = { '1': 'team_admin' }
      store.ownedResources = { teams: [1], boards: [2], tasks: [3], subtasks: [4] }
      store.loaded = true
      store.loadError = '测试错误'

      store.resetPermissions()

      expect(store.globalRole).toBe('member')
      expect(store.teamRoles).toEqual({})
      expect(store.ownedResources).toEqual({
        teams: [],
        boards: [],
        tasks: [],
        subtasks: [],
      })
      expect(store.loaded).toBe(false)
      expect(store.loadError).toBeNull()
    })
  })

  describe('fetchPermissions', () => {
    it('成功获取权限数据', async () => {
      const { getPermissions } = await import('@/api/auth')
      const mockData = {
        globalRole: 'admin',
        teamRoles: { '1': 'team_admin' },
        ownedResources: {
          teams: [1],
          boards: [2],
          tasks: [3],
          subtasks: [4],
        },
      }
      vi.mocked(getPermissions).mockResolvedValue({
        data: { data: mockData },
      } as any)

      const store = usePermissionStore()
      await store.fetchPermissions()

      expect(store.globalRole).toBe('admin')
      expect(store.teamRoles).toEqual({ '1': 'team_admin' })
      expect(store.ownedResources).toEqual(mockData.ownedResources)
      expect(store.loaded).toBe(true)
    })

    it('获取失败时重置权限数据并设置错误信息', async () => {
      const { getPermissions } = await import('@/api/auth')
      vi.mocked(getPermissions).mockRejectedValue(new Error('网络错误'))

      // Mock console.warn 以抑制预期的警告日志
      const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {})

      const store = usePermissionStore()
      store.globalRole = 'admin'
      store.loaded = true

      await store.fetchPermissions()

      expect(store.globalRole).toBe('member')
      expect(store.loaded).toBe(false)
      expect(store.loadError).toBe('网络错误')
      expect(warnSpy).toHaveBeenCalledWith('获取权限数据失败:', expect.any(Error))

      warnSpy.mockRestore()
    })

    it('成功获取时清除之前的错误信息', async () => {
      const { getPermissions } = await import('@/api/auth')
      const mockData = {
        globalRole: 'member',
        teamRoles: {},
        ownedResources: { teams: [], boards: [], tasks: [], subtasks: [] },
      }
      vi.mocked(getPermissions).mockResolvedValue({
        data: { data: mockData },
      } as any)

      const store = usePermissionStore()
      store.loadError = '之前的错误'

      await store.fetchPermissions()

      expect(store.loadError).toBeNull()
      expect(store.loaded).toBe(true)
    })
  })
})
