/**
 * 团队Store测试
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useTeamStore } from '@/stores/team'

// Mock API模块
vi.mock('@/api/team', () => ({
  getMyTeams: vi.fn(),
  getTeam: vi.fn(),
  getTeamMembers: vi.fn(),
  createTeam: vi.fn(),
  updateTeam: vi.fn(),
  deleteTeam: vi.fn(),
  addTeamMember: vi.fn(),
  batchAddMembers: vi.fn(),
  updateMemberRole: vi.fn(),
  removeMember: vi.fn(),
  leaveTeam: vi.fn()
}))

import * as teamApi from '@/api/team'

describe('useTeamStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('初始状态', () => {
    it('teams初始为空数组', () => {
      const store = useTeamStore()
      expect(store.teams).toEqual([])
    })

    it('currentTeam初始为null', () => {
      const store = useTeamStore()
      expect(store.currentTeam).toBeNull()
    })

    it('currentMembers初始为空数组', () => {
      const store = useTeamStore()
      expect(store.currentMembers).toEqual([])
    })

    it('loading状态初始为false', () => {
      const store = useTeamStore()
      expect(store.teamsLoading).toBe(false)
      expect(store.teamDetailLoading).toBe(false)
      expect(store.membersLoading).toBe(false)
    })
  })

  describe('memberUserIds计算属性', () => {
    it('返回成员user_id集合', () => {
      const store = useTeamStore()
      store.currentMembers = [
        { user_id: 1 },
        { user_id: 2 },
        { user_id: 3 }
      ] as any

      expect(store.memberUserIds.has(1)).toBe(true)
      expect(store.memberUserIds.has(2)).toBe(true)
      expect(store.memberUserIds.has(999)).toBe(false)
    })
  })

  describe('fetchTeams', () => {
    it('成功获取团队列表', async () => {
      const mockTeams = [
        { id: 1, name: '团队1' },
        { id: 2, name: '团队2' }
      ]
      vi.mocked(teamApi.getMyTeams).mockResolvedValue({
        data: { code: 0, data: mockTeams }
      } as any)

      const store = useTeamStore()
      await store.fetchTeams()

      expect(store.teams).toEqual(mockTeams)
      expect(store.teamsLoading).toBe(false)
    })
  })

  describe('fetchTeamDetail', () => {
    it('成功获取团队详情', async () => {
      const mockTeam = { id: 1, name: '测试团队' }
      vi.mocked(teamApi.getTeam).mockResolvedValue({
        data: { code: 0, data: mockTeam }
      } as any)

      const store = useTeamStore()
      const result = await store.fetchTeamDetail(1)

      expect(result).toEqual(mockTeam)
      expect(store.currentTeam).toEqual(mockTeam)
    })
  })

  describe('fetchMembers', () => {
    it('成功获取成员列表', async () => {
      const mockMembers = [
        { id: 1, user_id: 1, role: 'admin' },
        { id: 2, user_id: 2, role: 'member' }
      ]
      vi.mocked(teamApi.getTeamMembers).mockResolvedValue({
        data: { code: 0, data: mockMembers }
      } as any)

      const store = useTeamStore()
      const result = await store.fetchMembers(1)

      expect(result).toEqual(mockMembers)
      expect(store.currentMembers).toEqual(mockMembers)
    })
  })

  describe('addTeam', () => {
    it('成功创建团队并添加到列表', async () => {
      const newTeam = { id: 3, name: '新团队' }
      vi.mocked(teamApi.createTeam).mockResolvedValue({
        data: { code: 0, data: newTeam }
      } as any)

      const store = useTeamStore()
      const result = await store.addTeam({ name: '新团队' })

      expect(result).toEqual(newTeam)
      expect(store.teams[0]).toEqual(newTeam)
    })
  })

  describe('editTeam', () => {
    it('成功更新团队', async () => {
      const updatedTeam = { id: 1, name: '更新后', description: '新描述', updated_at: '2024-01-01' }
      vi.mocked(teamApi.updateTeam).mockResolvedValue({
        data: { code: 0, data: updatedTeam }
      } as any)

      const store = useTeamStore()
      store.currentTeam = { id: 1, name: '原名' } as any
      store.teams = [{ id: 1, name: '原名' }] as any

      await store.editTeam(1, { name: '更新后' })

      expect(store.currentTeam?.name).toBe('更新后')
    })
  })

  describe('removeTeam', () => {
    it('成功删除团队', async () => {
      vi.mocked(teamApi.deleteTeam).mockResolvedValue({
        data: { code: 0 }
      } as any)

      const store = useTeamStore()
      store.teams = [
        { id: 1, name: '团队1' },
        { id: 2, name: '团队2' }
      ] as any
      store.currentTeam = { id: 1, name: '团队1' } as any

      await store.removeTeam(1)

      expect(store.teams.length).toBe(1)
      expect(store.currentTeam).toBeNull()
    })
  })

  describe('addMember', () => {
    it('成功添加成员', async () => {
      const newMember = { id: 3, user_id: 3, role: 'member' }
      vi.mocked(teamApi.addTeamMember).mockResolvedValue({
        data: { code: 0, data: newMember }
      } as any)

      const store = useTeamStore()
      store.currentMembers = [{ id: 1, user_id: 1 }] as any

      await store.addMember(1, { user_id: 3 })

      expect(store.currentMembers.length).toBe(2)
    })
  })

  describe('changeMemberRole', () => {
    it('成功更新成员角色', async () => {
      vi.mocked(teamApi.updateMemberRole).mockResolvedValue({
        data: { code: 0, data: { role: 'admin' } }
      } as any)

      const store = useTeamStore()
      store.currentMembers = [{ id: 1, user_id: 1, role: 'member' }] as any

      await store.changeMemberRole(1, 1, 'admin')

      expect(store.currentMembers[0].role).toBe('admin')
    })
  })

  describe('kickMember', () => {
    it('成功移除成员', async () => {
      vi.mocked(teamApi.removeMember).mockResolvedValue({
        data: { code: 0 }
      } as any)

      const store = useTeamStore()
      store.currentMembers = [
        { id: 1, user_id: 1 },
        { id: 2, user_id: 2 }
      ] as any

      await store.kickMember(1, 1)

      expect(store.currentMembers.length).toBe(1)
    })
  })

  describe('exitTeam', () => {
    it('成功离开团队', async () => {
      vi.mocked(teamApi.leaveTeam).mockResolvedValue({
        data: { code: 0 }
      } as any)

      const store = useTeamStore()
      store.teams = [{ id: 1, name: '团队1' }] as any
      store.currentTeam = { id: 1, name: '团队1' } as any

      await store.exitTeam(1)

      expect(store.teams.length).toBe(0)
      expect(store.currentTeam).toBeNull()
    })
  })

  describe('clearCurrentTeam', () => {
    it('清除当前团队状态', () => {
      const store = useTeamStore()
      store.currentTeam = { id: 1, name: '测试' } as any
      store.currentMembers = [{ id: 1 }] as any

      store.clearCurrentTeam()

      expect(store.currentTeam).toBeNull()
      expect(store.currentMembers).toEqual([])
    })
  })
})
