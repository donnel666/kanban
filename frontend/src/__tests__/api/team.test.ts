/**
 * Team API测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// Mock request模块
vi.mock('@/api/request', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn()
  }
}))

import request from '@/api/request'
import {
  getMyTeams,
  getTeam,
  createTeam,
  updateTeam,
  deleteTeam,
  getTeamMembers,
  addTeamMember,
  batchAddMembers,
  updateMemberRole,
  removeMember,
  leaveTeam
} from '@/api/team'

describe('Team API', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('getMyTeams', () => {
    it('获取我的团队列表', async () => {
      const mockResponse = { data: { code: 0, data: [] } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      await getMyTeams()

      expect(request.get).toHaveBeenCalledWith('/teams')
    })
  })

  describe('getTeam', () => {
    it('获取团队详情', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      await getTeam(1)

      expect(request.get).toHaveBeenCalledWith('/teams/1')
    })
  })

  describe('createTeam', () => {
    it('创建团队', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.post).mockResolvedValue(mockResponse)

      await createTeam({ name: '新团队' })

      expect(request.post).toHaveBeenCalledWith('/teams', { name: '新团队' })
    })
  })

  describe('updateTeam', () => {
    it('更新团队', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.put).mockResolvedValue(mockResponse)

      await updateTeam(1, { name: '更新名称' })

      expect(request.put).toHaveBeenCalledWith('/teams/1', { name: '更新名称' })
    })
  })

  describe('deleteTeam', () => {
    it('删除团队', async () => {
      const mockResponse = { data: { code: 0 } }
      vi.mocked(request.delete).mockResolvedValue(mockResponse)

      await deleteTeam(1)

      expect(request.delete).toHaveBeenCalledWith('/teams/1')
    })
  })

  describe('成员管理', () => {
    it('getTeamMembers获取成员', async () => {
      const mockResponse = { data: { code: 0, data: [] } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      await getTeamMembers(1)

      expect(request.get).toHaveBeenCalledWith('/teams/1/members')
    })

    it('addTeamMember添加成员', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.post).mockResolvedValue(mockResponse)

      await addTeamMember(1, { user_id: 2 })

      expect(request.post).toHaveBeenCalledWith('/teams/1/members', { user_id: 2 })
    })

    it('batchAddMembers批量添加', async () => {
      const mockResponse = { data: { code: 0, data: { success: [], failed: [] } } }
      vi.mocked(request.post).mockResolvedValue(mockResponse)

      await batchAddMembers(1, { user_ids: [2, 3] })

      expect(request.post).toHaveBeenCalledWith('/teams/1/members/batch', {
        user_ids: [2, 3]
      })
    })

    it('updateMemberRole更新角色', async () => {
      const mockResponse = { data: { code: 0, data: { role: 'admin' } } }
      vi.mocked(request.put).mockResolvedValue(mockResponse)

      await updateMemberRole(1, 2, { role: 'admin' })

      expect(request.put).toHaveBeenCalledWith('/teams/1/members/2', { role: 'admin' })
    })

    it('removeMember移除成员', async () => {
      const mockResponse = { data: { code: 0 } }
      vi.mocked(request.delete).mockResolvedValue(mockResponse)

      await removeMember(1, 2)

      expect(request.delete).toHaveBeenCalledWith('/teams/1/members/2')
    })

    it('leaveTeam离开团队', async () => {
      const mockResponse = { data: { code: 0 } }
      vi.mocked(request.post).mockResolvedValue(mockResponse)

      await leaveTeam(1)

      expect(request.post).toHaveBeenCalledWith('/teams/1/leave')
    })
  })
})
