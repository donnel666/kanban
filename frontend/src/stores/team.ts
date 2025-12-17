import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import {
  type TeamWithCreator,
  type TeamMember,
  type BatchAddResult,
  getMyTeams,
  getTeam,
  getTeamMembers,
  createTeam,
  updateTeam,
  deleteTeam,
  addTeamMember,
  batchAddMembers,
  updateMemberRole,
  removeMember,
  leaveTeam,
  type CreateTeamParams,
  type UpdateTeamParams,
  type AddMemberParams,
  type BatchAddMembersParams,
  type UpdateMemberRoleParams,
  type TeamRole
} from '@/api/team'

export const useTeamStore = defineStore('team', () => {
  // 团队列表
  const teams = ref<TeamWithCreator[]>([])

  // 当前选中的团队
  const currentTeam = ref<TeamWithCreator | null>(null)

  // 最后访问的团队路由
  const lastTeamRoute = ref<string | null>(localStorage.getItem('lastTeamRoute'))

  // 当前团队的成员列表
  const currentMembers = ref<TeamMember[]>([])

  // 分离的加载状态
  const teamsLoading = ref(false)
  const teamDetailLoading = ref(false)
  const membersLoading = ref(false)

  // 兼容旧的 loading 属性（任一加载中即为 true）
  const loading = computed(() => teamsLoading.value || teamDetailLoading.value || membersLoading.value)

  // 当前成员的 user_id 集合（用于快速查找）
  const memberUserIds = computed(() => new Set(currentMembers.value.map(m => m.user_id)))

  // 获取我的团队列表
  async function fetchTeams() {
    teamsLoading.value = true
    try {
      const res = await getMyTeams()
      teams.value = res.data.data
    } finally {
      teamsLoading.value = false
    }
  }

  // 获取团队详情
  async function fetchTeamDetail(teamId: number) {
    teamDetailLoading.value = true
    try {
      const res = await getTeam(teamId)
      currentTeam.value = res.data.data
      return res.data.data
    } finally {
      teamDetailLoading.value = false
    }
  }

  // 获取团队成员
  async function fetchMembers(teamId: number) {
    membersLoading.value = true
    try {
      const res = await getTeamMembers(teamId)
      currentMembers.value = res.data.data
      return res.data.data
    } finally {
      membersLoading.value = false
    }
  }

  // 创建团队
  async function addTeam(params: CreateTeamParams): Promise<TeamWithCreator> {
    const res = await createTeam(params)
    const newTeam = res.data.data
    // 直接添加到列表，避免额外请求
    teams.value.unshift(newTeam)
    return newTeam
  }

  // 更新团队
  async function editTeam(teamId: number, params: UpdateTeamParams) {
    const res = await updateTeam(teamId, params)
    const updatedData = res.data.data
    // 更新本地状态（保留 creator 信息）
    if (currentTeam.value?.id === teamId) {
      currentTeam.value = {
        ...currentTeam.value,
        name: updatedData.name,
        description: updatedData.description,
        updated_at: updatedData.updated_at,
      }
    }
    // 更新列表中的团队（保留 creator 信息）
    const teamInList = teams.value.find(t => t.id === teamId)
    if (teamInList) {
      teamInList.name = updatedData.name
      teamInList.description = updatedData.description
      teamInList.updated_at = updatedData.updated_at
    }
    return updatedData
  }

  // 删除团队
  async function removeTeam(teamId: number) {
    await deleteTeam(teamId)
    // 清除当前团队
    if (currentTeam.value?.id === teamId) {
      currentTeam.value = null
      currentMembers.value = []
    }
    // 从列表中移除
    teams.value = teams.value.filter(t => t.id !== teamId)
  }

  // 添加成员
  async function addMember(teamId: number, params: AddMemberParams) {
    const res = await addTeamMember(teamId, params)
    // 添加到成员列表
    currentMembers.value.push(res.data.data)
    return res.data.data
  }

  // 批量添加成员
  async function batchAddTeamMembers(teamId: number, params: BatchAddMembersParams): Promise<BatchAddResult> {
    const res = await batchAddMembers(teamId, params)
    // 刷新成员列表
    await fetchMembers(teamId)
    return res.data.data
  }

  // 更新成员角色
  async function changeMemberRole(teamId: number, userId: number, role: TeamRole) {
    const params: UpdateMemberRoleParams = { role }
    const res = await updateMemberRole(teamId, userId, params)
    // 更新本地成员角色
    const member = currentMembers.value.find(m => m.user_id === userId)
    if (member) {
      member.role = role
    }
    return res.data.data
  }

  // 移除成员
  async function kickMember(teamId: number, userId: number) {
    await removeMember(teamId, userId)
    // 从本地列表移除
    currentMembers.value = currentMembers.value.filter(m => m.user_id !== userId)
  }

  // 离开团队
  async function exitTeam(teamId: number) {
    await leaveTeam(teamId)
    // 清除当前团队
    if (currentTeam.value?.id === teamId) {
      currentTeam.value = null
      currentMembers.value = []
    }
    // 从列表中移除
    teams.value = teams.value.filter(t => t.id !== teamId)
  }

  // 清除当前团队状态
  function clearCurrentTeam() {
    currentTeam.value = null
    currentMembers.value = []
  }

  // 设置最后访问的团队路由
  function setLastTeamRoute(route: string | null) {
    lastTeamRoute.value = route
    if (route) {
      localStorage.setItem('lastTeamRoute', route)
    } else {
      localStorage.removeItem('lastTeamRoute')
    }
  }

  return {
    teams,
    currentTeam,
    currentMembers,
    lastTeamRoute,
    loading,
    teamsLoading,
    teamDetailLoading,
    membersLoading,
    memberUserIds,
    fetchTeams,
    fetchTeamDetail,
    fetchMembers,
    addTeam,
    editTeam,
    removeTeam,
    addMember,
    batchAddTeamMembers,
    changeMemberRole,
    kickMember,
    exitTeam,
    clearCurrentTeam,
    setLastTeamRoute
  }
})
