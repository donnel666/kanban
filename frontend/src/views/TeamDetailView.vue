<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useMessage, useDialog, type SelectOption } from 'naive-ui'
import { useTeamStore } from '@/stores/team'
import { useUserStore } from '@/stores/user'
import { usePermissionStore } from '@/stores/permission'
import { searchUsers, getAllActiveUsers, getErrorMessage, type TeamRole } from '@/api/team'
import type { UserInfoData } from '@/api/auth'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const teamStore = useTeamStore()
const userStore = useUserStore()
const permissionStore = usePermissionStore()

const teamId = computed(() => Number(route.params.id))

const showEditModal = ref(false)
const editForm = ref({ name: '', description: '' })
const editing = ref(false)

const showAddMemberModal = ref(false)
const searchKeyword = ref('')
const searchResults = ref<UserInfoData[]>([])
const selectedUserIds = ref<number[]>([])
const searching = ref(false)
const hasSearched = ref(false)
const adding = ref(false)

// 防抖定时器
let searchTimer: ReturnType<typeof setTimeout> | null = null

// 使用权限系统检查
const canManageTeam = computed(() => {
  return permissionStore.canManageTeam(teamId.value)
})

const isTeamOwner = computed(() => {
  return permissionStore.isTeamOwner(teamId.value)
})

// 兼容旧逻辑：检查是否是团队成员中的管理员
const isAdmin = computed(() => {
  if (permissionStore.isSystemAdmin || permissionStore.isAdmin) return true
  const member = teamStore.currentMembers.find(m => m.user_id === userStore.userInfo?.id)
  return member?.role === 'admin'
})

// 兼容旧逻辑：检查是否是创建者（权限数据未加载时的备用判断）
const isCreator = computed(() => {
  return teamStore.currentTeam?.creator_id === userStore.userInfo?.id
})

// 统一的删除权限判断：优先使用权限系统，兼容旧逻辑
const canDeleteTeam = computed(() => {
  return isTeamOwner.value || isCreator.value
})

function goBack() {
  router.push('/teams')
}

async function loadData() {
  try {
    await Promise.all([
      teamStore.fetchTeamDetail(teamId.value),
      teamStore.fetchMembers(teamId.value)
    ])
  } catch (error) {
    const err = error as { response?: { status?: number } }
    if (err.response?.status === 403 || err.response?.status === 404) {
      message.error(getErrorMessage(error, '无法访问此团队'))
      router.push('/teams')
    } else {
      message.error(getErrorMessage(error, '加载团队数据失败'))
    }
  }
}

onMounted(() => {
  loadData()
})

onUnmounted(() => {
  if (searchTimer) clearTimeout(searchTimer)
  teamStore.clearCurrentTeam()
})

watch(teamId, () => {
  loadData()
})

function openEditModal() {
  if (!teamStore.currentTeam) return
  editForm.value = {
    name: teamStore.currentTeam.name,
    description: teamStore.currentTeam.description || ''
  }
  showEditModal.value = true
}

async function handleSaveEdit() {
  if (!editForm.value.name.trim()) {
    message.warning('请输入团队名称')
    return
  }
  editing.value = true
  try {
    await teamStore.editTeam(teamId.value, {
      name: editForm.value.name.trim(),
      description: editForm.value.description.trim() || undefined
    })
    message.success('保存成功')
    showEditModal.value = false
  } catch (error) {
    message.error(getErrorMessage(error, '保存失败'))
  } finally {
    editing.value = false
  }
}

function handleDeleteTeam() {
  dialog.warning({
    title: '确认删除',
    content: '删除团队后，所有成员关系将被清除，此操作不可恢复。确定要删除吗？',
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await teamStore.removeTeam(teamId.value)
        message.success('删除成功')
        router.push('/teams')
      } catch (error) {
        message.error(getErrorMessage(error, '删除失败'))
      }
    }
  })
}

function handleLeaveTeam() {
  dialog.warning({
    title: '确认离开',
    content: '确定要离开此团队吗？',
    positiveText: '离开',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await teamStore.exitTeam(teamId.value)
        message.success('已离开团队')
        router.push('/teams')
      } catch (error) {
        message.error(getErrorMessage(error, '操作失败'))
      }
    }
  })
}

async function handleSearch() {
  if (!searchKeyword.value.trim()) {
    searchResults.value = []
    hasSearched.value = false
    return
  }
  searching.value = true
  try {
    const res = await searchUsers(searchKeyword.value.trim())
    // 过滤掉已是成员的用户
    searchResults.value = res.data.data.filter(u => !teamStore.memberUserIds.has(u.id))
    hasSearched.value = true
  } catch {
    message.error('搜索失败')
  } finally {
    searching.value = false
  }
}

// 一键全选系统用户
async function handleSelectAll() {
  searching.value = true
  try {
    const res = await getAllActiveUsers()
    // 过滤掉已是成员的用户
    searchResults.value = res.data.data.filter(u => !teamStore.memberUserIds.has(u.id))
    // 全选所有可添加的用户
    selectedUserIds.value = searchResults.value.map(u => u.id)
    hasSearched.value = true
    message.success(`已选择 ${selectedUserIds.value.length} 个用户`)
  } catch {
    message.error('获取用户列表失败')
  } finally {
    searching.value = false
  }
}

// 监听输入自动搜索（防抖）
watch(searchKeyword, (val) => {
  if (searchTimer) clearTimeout(searchTimer)
  if (!val.trim()) {
    searchResults.value = []
    hasSearched.value = false
    return
  }
  searchTimer = setTimeout(() => {
    handleSearch()
  }, 300)
})

// 弹窗关闭时重置状态
watch(showAddMemberModal, (val) => {
  if (!val) {
    searchKeyword.value = ''
    searchResults.value = []
    selectedUserIds.value = []
    hasSearched.value = false
  }
})

// 切换用户选择
function toggleUserSelection(userId: number) {
  const index = selectedUserIds.value.indexOf(userId)
  if (index === -1) {
    selectedUserIds.value.push(userId)
  } else {
    selectedUserIds.value.splice(index, 1)
  }
}

async function handleAddMembers() {
  if (selectedUserIds.value.length === 0) {
    message.warning('请选择要添加的用户')
    return
  }
  adding.value = true
  try {
    const result = await teamStore.batchAddTeamMembers(teamId.value, {
      user_ids: selectedUserIds.value
    })
    if (result.failed.length > 0) {
      message.warning(`部分用户添加失败: ${result.failed.map(f => f.reason).join(', ')}`)
    } else {
      message.success('添加成功')
    }
    showAddMemberModal.value = false
  } catch (error) {
    message.error(getErrorMessage(error, '添加失败'))
  } finally {
    adding.value = false
  }
}

async function handleChangeRole(userId: number, newRole: TeamRole) {
  try {
    await teamStore.changeMemberRole(teamId.value, userId, newRole)
    message.success('角色已更新')
  } catch (error) {
    message.error(getErrorMessage(error, '更新失败'))
    // 刷新成员列表恢复状态
    await teamStore.fetchMembers(teamId.value)
  }
}

function handleRemoveMember(userId: number, displayName: string) {
  dialog.warning({
    title: '确认移除',
    content: `确定要将 ${displayName} 移出团队吗？`,
    positiveText: '移除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await teamStore.kickMember(teamId.value, userId)
        message.success('已移除')
      } catch (error) {
        message.error(getErrorMessage(error, '移除失败'))
      }
    }
  })
}

const roleOptions: SelectOption[] = [
  { label: '管理员', value: 'admin' },
  { label: '成员', value: 'member' }
]

// 获取用户头像字符
function getAvatarChar(name: string): string {
  return name?.charAt(0)?.toUpperCase() || 'U'
}
</script>

<template>
  <div class="team-detail">
    <n-spin :show="teamStore.teamDetailLoading">
      <div v-if="teamStore.currentTeam" class="detail-container">
        <!-- 顶部工具栏 -->
        <div class="toolbar">
          <n-button text @click="goBack">
            <template #icon>
              <n-icon>
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
                  <path fill="currentColor" d="M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z"/>
                </svg>
              </n-icon>
            </template>
            返回
          </n-button>
          <div class="toolbar-right">
            <n-tooltip :disabled="canManageTeam">
              <template #trigger>
                <n-button :disabled="!canManageTeam" @click="openEditModal">编辑</n-button>
              </template>
              需要团队管理员权限
            </n-tooltip>
            <n-tooltip v-if="canDeleteTeam" :disabled="canDeleteTeam">
              <template #trigger>
                <n-button type="error" :disabled="!canDeleteTeam" @click="handleDeleteTeam">删除</n-button>
              </template>
              只有团队创建者可以删除团队
            </n-tooltip>
            <n-button v-if="!isCreator" @click="handleLeaveTeam">离开</n-button>
          </div>
        </div>

        <!-- 团队信息 -->
        <div class="team-info">
          <h1>{{ teamStore.currentTeam.name }}</h1>
          <p v-if="teamStore.currentTeam.description" class="desc">
            {{ teamStore.currentTeam.description }}
          </p>
          <div class="meta">
            <span>创建者: {{ teamStore.currentTeam.creator.display_name }}</span>
            <span>创建时间: {{ new Date(teamStore.currentTeam.created_at).toLocaleString() }}</span>
          </div>
        </div>

        <!-- 成员列表 -->
        <div class="members-section">
          <div class="section-header">
            <span>团队成员 ({{ teamStore.currentMembers.length }})</span>
            <n-tooltip :disabled="canManageTeam">
              <template #trigger>
                <n-button type="primary" size="small" :disabled="!canManageTeam" @click="showAddMemberModal = true">
                  添加成员
                </n-button>
              </template>
              需要团队管理员权限
            </n-tooltip>
          </div>
          <n-spin :show="teamStore.membersLoading">
            <n-table :bordered="false" :single-line="false">
              <thead>
                <tr>
                  <th style="width: 60px">头像</th>
                  <th>用户名</th>
                  <th>显示名称</th>
                  <th style="width: 120px">角色</th>
                  <th>加入时间</th>
                  <th style="width: 80px">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="member in teamStore.currentMembers" :key="member.id">
                  <td>
                    <n-avatar :size="32" round>
                      {{ getAvatarChar(member.user.display_name) }}
                    </n-avatar>
                  </td>
                  <td>{{ member.user.username }}</td>
                  <td>{{ member.user.display_name }}</td>
                  <td>
                    <n-select
                      v-if="member.user_id !== teamStore.currentTeam?.creator_id"
                      :value="member.role"
                      :options="roleOptions"
                      :disabled="!isAdmin"
                      size="small"
                      style="width: 100px"
                      @update:value="(val: TeamRole) => handleChangeRole(member.user_id, val)"
                    />
                    <n-tag v-else :type="member.role === 'admin' ? 'success' : 'default'">
                      {{ member.role === 'admin' ? '管理员' : '成员' }}
                    </n-tag>
                  </td>
                  <td>{{ new Date(member.joined_at).toLocaleString() }}</td>
                  <td>
                    <n-button
                      v-if="member.user_id !== teamStore.currentTeam?.creator_id"
                      text
                      type="error"
                      size="small"
                      :disabled="!isAdmin"
                      @click="handleRemoveMember(member.user_id, member.user.display_name)"
                    >
                      移除
                    </n-button>
                    <span v-else class="creator-tag">创建者</span>
                  </td>
                </tr>
              </tbody>
            </n-table>
          </n-spin>
        </div>
      </div>
    </n-spin>

    <!-- 编辑团队弹窗 -->
    <n-modal v-model:show="showEditModal" preset="dialog" title="编辑团队">
      <n-form>
        <n-form-item label="团队名称" required>
          <n-input
            v-model:value="editForm.name"
            placeholder="请输入团队名称"
            maxlength="100"
            show-count
          />
        </n-form-item>
        <n-form-item label="团队描述">
          <n-input
            v-model:value="editForm.description"
            type="textarea"
            placeholder="请输入团队描述（可选）"
            :rows="3"
          />
        </n-form-item>
      </n-form>
      <template #action>
        <n-button @click="showEditModal = false">取消</n-button>
        <n-button type="primary" :loading="editing" @click="handleSaveEdit">保存</n-button>
      </template>
    </n-modal>

    <!-- 添加成员弹窗 -->
    <n-modal v-model:show="showAddMemberModal" preset="card" title="添加成员" style="width: 480px">
      <div class="add-member-content">
        <div class="search-row">
          <n-input
            v-model:value="searchKeyword"
            placeholder="搜索用户名或显示名称"
            clearable
            style="flex: 1"
          >
            <template #suffix>
              <n-icon color="#999">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
                  <path fill="currentColor" d="M15.5 14h-.79l-.28-.27A6.471 6.471 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z"/>
                </svg>
              </n-icon>
            </template>
          </n-input>
          <n-button v-if="permissionStore.isAdmin" type="primary" ghost @click="handleSelectAll">全选系统用户</n-button>
        </div>

        <n-spin :show="searching">
          <div class="user-list">
            <div v-if="searchResults.length > 0" class="user-items">
              <n-checkbox-group v-model:value="selectedUserIds">
                <div
                  v-for="user in searchResults"
                  :key="user.id"
                  class="user-item"
                  :class="{ selected: selectedUserIds.includes(user.id) }"
                  @click="toggleUserSelection(user.id)"
                >
                  <n-checkbox :value="user.id" @click.stop />
                  <n-avatar :size="32" round>{{ getAvatarChar(user.display_name) }}</n-avatar>
                  <div class="user-info">
                    <div class="user-name">{{ user.display_name }}</div>
                    <div class="user-username">@{{ user.username }}</div>
                  </div>
                </div>
              </n-checkbox-group>
            </div>
            <n-empty
              v-else-if="hasSearched && searchResults.length === 0"
              description="未找到匹配的用户"
              style="padding: 40px 0"
            />
            <div v-else class="search-hint">输入关键词搜索用户</div>
          </div>
        </n-spin>
      </div>
      <template #footer>
        <div class="modal-footer">
          <span v-if="selectedUserIds.length > 0" class="selected-count">
            已选 {{ selectedUserIds.length }} 人
          </span>
          <div class="footer-actions">
            <n-button @click="showAddMemberModal = false">取消</n-button>
            <n-button
              type="primary"
              :loading="adding"
              :disabled="selectedUserIds.length === 0"
              @click="handleAddMembers"
            >
              确认添加
            </n-button>
          </div>
        </div>
      </template>
    </n-modal>
  </div>
</template>

<style scoped>
.team-detail {
  min-height: calc(100vh - var(--header-height, 56px) - 48px);
}

.detail-container {
  background: #fff;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
}

.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 20px;
  border-bottom: 1px solid #f0f0f0;
}

.toolbar-right {
  display: flex;
  gap: 8px;
}

.team-info {
  padding: 20px;
  border-bottom: 1px solid #f0f0f0;
}

.team-info h1 {
  margin: 0 0 8px;
  font-size: 20px;
}

.team-info .desc {
  margin: 0 0 12px;
  color: #666;
}

.team-info .meta {
  display: flex;
  gap: 24px;
  color: #999;
  font-size: 13px;
}

.members-section {
  flex: 1;
  padding: 20px;
  overflow: auto;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  font-weight: 600;
}

.creator-tag {
  color: #999;
  font-size: 12px;
}

.add-member-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.search-row {
  display: flex;
  gap: 12px;
  align-items: center;
}

.user-list {
  min-height: 200px;
  max-height: 320px;
  overflow-y: auto;
  border: 1px solid #e8e8e8;
  border-radius: 6px;
}

.user-items {
  padding: 8px;
}

.user-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.2s;
}

.user-item:hover {
  background: #f5f5f5;
}

.user-item.selected {
  background: #e6f7ff;
}

.user-info {
  flex: 1;
}

.user-name {
  font-size: 14px;
  font-weight: 500;
  color: #333;
}

.user-username {
  font-size: 12px;
  color: #999;
}

.search-hint {
  padding: 60px 0;
  text-align: center;
  color: #999;
  font-size: 14px;
}

.modal-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.selected-count {
  color: #18a058;
  font-size: 14px;
}

.footer-actions {
  display: flex;
  gap: 8px;
}
</style>
