/**
 * TeamDetailView视图测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

// Mock naive-ui
const messageMocks = {
  warning: vi.fn(),
  success: vi.fn(),
  error: vi.fn()
}

vi.mock('naive-ui', () => ({
  NButton: { template: '<button><slot /></button>' },
  NSpin: { template: '<div class="n-spin"><slot /></div>', props: ['show'] },
  NModal: { template: '<div v-if="show"><slot /><slot name="action" /><slot name="footer" /></div>', props: ['show'] },
  NForm: { template: '<form><slot /></form>' },
  NFormItem: { template: '<div><slot /></div>' },
  NInput: { template: '<input />' },
  NSelect: { template: '<div class="n-select"><slot /></div>', props: ['value', 'options'] },
  NTable: { template: '<table><slot /></table>' },
  NTag: { template: '<span><slot /></span>' },
  NSpace: { template: '<div><slot /></div>' },
  NIcon: { template: '<span><slot /></span>' },
  NEmpty: { template: '<div class="n-empty"><slot /></div>' },
  NCheckbox: { template: '<input type="checkbox" />' },
  NCheckboxGroup: { template: '<div><slot /></div>' },
  NAvatar: { template: '<span><slot /></span>' },
  useMessage: () => messageMocks,
  useDialog: () => ({
    warning: (opts: any) => opts?.onPositiveClick?.()
  })
}))

// Mock vue-router
const mockPush = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: mockPush,
    back: vi.fn()
  }),
  useRoute: () => ({
    params: { id: '1' }
  })
}))

const teamStoreMock = {
  currentTeam: {
    id: 1,
    name: '测试团队',
    description: '描述',
    creator_id: 1,
    creator: { id: 1, display_name: '创建者' },
    created_at: '2024-01-01T00:00:00Z'
  },
  currentMembers: [
    { id: 1, user_id: 1, role: 'admin', user: { id: 1, username: 'owner', display_name: '所有者' }, joined_at: '2024-01-01T00:00:00Z' }
  ],
  memberUserIds: new Set([1]),
  teamDetailLoading: false,
  membersLoading: false,
  fetchTeamDetail: vi.fn().mockResolvedValue({}),
  fetchMembers: vi.fn().mockResolvedValue([]),
  editTeam: vi.fn().mockResolvedValue({}),
  removeTeam: vi.fn().mockResolvedValue({}),
  exitTeam: vi.fn().mockResolvedValue({}),
  batchAddTeamMembers: vi.fn().mockResolvedValue({ failed: [] }),
  changeMemberRole: vi.fn().mockResolvedValue({}),
  kickMember: vi.fn().mockResolvedValue({}),
  clearCurrentTeam: vi.fn()
}

const userStoreMock = {
  userInfo: { id: 1, username: 'owner' }
}

vi.mock('@/stores/team', () => ({
  useTeamStore: vi.fn(() => teamStoreMock)
}))

vi.mock('@/stores/user', () => ({
  useUserStore: vi.fn(() => userStoreMock)
}))

vi.mock('@/api/team', () => ({
  searchUsers: vi.fn(async () => ({
    data: { data: [{ id: 2, username: 'user2', display_name: '用户2' }] }
  })),
  getErrorMessage: (_err: any, def: string) => def
}))

import TeamDetailView from '@/views/TeamDetailView.vue'
import { searchUsers } from '@/api/team'

describe('TeamDetailView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockPush.mockReset()
    teamStoreMock.memberUserIds = new Set([1])
    teamStoreMock.currentMembers = [
      { id: 1, user_id: 1, role: 'admin', user: { id: 1, username: 'owner', display_name: '所有者' }, joined_at: '2024-01-01T00:00:00Z' }
    ]
  })

  it('加载数据并渲染', async () => {
    const wrapper = mount(TeamDetailView)
    await flushPromises()

    expect(teamStoreMock.fetchTeamDetail).toHaveBeenCalledWith(1)
    expect(teamStoreMock.fetchMembers).toHaveBeenCalledWith(1)
    expect(wrapper.find('.team-detail').exists()).toBe(true)
  })

  it('编辑保存、添加成员、切换角色、移除成员', async () => {
    const wrapper = mount(TeamDetailView)
    await flushPromises()

    // 保存编辑
    ;(wrapper.vm as any).editForm.name = '新团队'
    await (wrapper.vm as any).handleSaveEdit()
    expect(teamStoreMock.editTeam).toHaveBeenCalledWith(1, expect.objectContaining({ name: '新团队' }))

    // 搜索并添加成员
    ;(wrapper.vm as any).searchKeyword = 'user'
    await (wrapper.vm as any).handleSearch()
    expect(searchUsers).toHaveBeenCalled()
    ;(wrapper.vm as any).searchResults = [{ id: 2, username: 'user2', display_name: '用户2' }]
    ;(wrapper.vm as any).selectedUserIds = [2]
    await (wrapper.vm as any).handleAddMembers()
    expect(teamStoreMock.batchAddTeamMembers).toHaveBeenCalledWith(1, { user_ids: [2] })

    // 切换角色
    await (wrapper.vm as any).handleChangeRole(1, 'member')
    expect(teamStoreMock.changeMemberRole).toHaveBeenCalledWith(1, 1, 'member')

    // 移除成员（自动确认）
    await (wrapper.vm as any).handleRemoveMember(1, '所有者')
    expect(teamStoreMock.kickMember).toHaveBeenCalledWith(1, 1)
  })

  it('异常分支与删除/退出流程', async () => {
    teamStoreMock.fetchTeamDetail.mockRejectedValueOnce({ response: { status: 403 } })
    const errorWrapper = mount(TeamDetailView)
    await flushPromises()
    expect(messageMocks.error).toHaveBeenCalled()
    expect(mockPush).toHaveBeenCalledWith('/teams')

    const wrapper = mount(TeamDetailView)
    await flushPromises()

    ;(wrapper.vm as any).editForm.name = ''
    await (wrapper.vm as any).handleSaveEdit()
    expect(messageMocks.warning).toHaveBeenCalled()

    await (wrapper.vm as any).handleDeleteTeam()
    expect(teamStoreMock.removeTeam).toHaveBeenCalledWith(1)

    await (wrapper.vm as any).handleLeaveTeam()
    expect(teamStoreMock.exitTeam).toHaveBeenCalledWith(1)

    await (wrapper.vm as any).handleChangeRole(1, 'admin')
    expect(teamStoreMock.changeMemberRole).toHaveBeenCalledWith(1, 1, 'admin')

    await (wrapper.vm as any).handleRemoveMember(1, '所有者')
    expect(teamStoreMock.kickMember).toHaveBeenCalledWith(1, 1)

    // 关闭弹窗重置选择
    ;(wrapper.vm as any).showAddMemberModal = true
    ;(wrapper.vm as any).showAddMemberModal = false
    expect((wrapper.vm as any).selectedUserIds.length).toBe(0)

    // 搜索失败分支
    vi.mocked(searchUsers).mockRejectedValueOnce(new Error('failed'))
    ;(wrapper.vm as any).searchKeyword = 'err'
    await (wrapper.vm as any).handleSearch()
    expect(messageMocks.error).toHaveBeenCalled()
  })
})
