<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage } from 'naive-ui'
import { useTeamStore } from '@/stores/team'
import { getErrorMessage } from '@/api/team'

defineOptions({ name: 'TeamsView' })

const router = useRouter()
const message = useMessage()
const teamStore = useTeamStore()

const showCreateModal = ref(false)
const createForm = ref({
  name: '',
  description: ''
})
const creating = ref(false)

onMounted(async () => {
  try {
    await teamStore.fetchTeams()
  } catch (error) {
    message.error(getErrorMessage(error, '加载团队列表失败'))
  }
})

function openCreateModal() {
  createForm.value = { name: '', description: '' }
  showCreateModal.value = true
}

async function handleCreate() {
  if (!createForm.value.name.trim()) {
    message.warning('请输入团队名称')
    return
  }
  creating.value = true
  try {
    await teamStore.addTeam({
      name: createForm.value.name.trim(),
      description: createForm.value.description.trim() || undefined
    })
    message.success('创建成功')
    showCreateModal.value = false
  } catch (error) {
    message.error(getErrorMessage(error, '创建失败'))
  } finally {
    creating.value = false
  }
}

function goToTeam(teamId: number) {
  router.push(`/teams/${teamId}`)
}

// 获取团队名称首字母作为头像
function getTeamInitial(name: string): string {
  if (!name) return '?'
  // 如果是中文，取第一个字
  const firstChar = name.charAt(0)
  if (/[\u4e00-\u9fa5]/.test(firstChar)) {
    return firstChar
  }
  // 英文取首字母大写
  return firstChar.toUpperCase()
}

// 根据团队名称生成一个稳定的颜色（浅色背景+深色文字）
function getTeamColor(name: string): { bg: string; text: string } {
  const colorPairs = [
    { bg: '#fef3e2', text: '#b8860b' }, // 暖黄
    { bg: '#f5e6e8', text: '#a0616a' }, // 玫瑰
    { bg: '#e8f4f3', text: '#5f9ea0' }, // 青绿
    { bg: '#f0e6f6', text: '#8b668b' }, // 淡紫
    { bg: '#e6f2e6', text: '#6b8e6b' }, // 草绿
    { bg: '#fff0e6', text: '#cd853f' }, // 杏橙
    { bg: '#e6ecf5', text: '#6b7b8c' }, // 灰蓝
    { bg: '#f5f0e6', text: '#8b7355' }, // 棕褐
  ]
  let hash = 0
  for (let i = 0; i < name.length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash)
  }
  return colorPairs[Math.abs(hash) % colorPairs.length] as { bg: string; text: string }
}
</script>

<template>
  <div class="teams-view">
    <n-spin :show="teamStore.teamsLoading">
      <!-- 空状态 -->
      <div v-if="!teamStore.teamsLoading && teamStore.teams.length === 0" class="empty-state">
        <n-empty description="您还没有加入任何团队">
          <template #extra>
            <n-button type="primary" @click="openCreateModal">创建团队</n-button>
          </template>
        </n-empty>
      </div>

      <!-- 团队网格 -->
      <div v-else class="team-grid">
        <!-- 创建卡片 -->
        <div class="create-card" @click="openCreateModal">
          <n-icon size="48" color="#999">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
              <path fill="currentColor" d="M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z"/>
            </svg>
          </n-icon>
          <span class="create-text">创建团队</span>
        </div>

        <!-- 团队卡片 - 横向布局 -->
        <div
          v-for="team in teamStore.teams"
          :key="team.id"
          class="team-card"
          @click="goToTeam(team.id)"
        >
          <div class="team-avatar" :style="{ backgroundColor: getTeamColor(team.name).bg, color: getTeamColor(team.name).text }">
            {{ getTeamInitial(team.name) }}
          </div>
          <div class="team-info">
            <div class="team-name">{{ team.name }}</div>
            <div class="team-desc">{{ team.description || '暂无描述' }}</div>
            <div class="team-footer">创建者: {{ team.creator.display_name }}</div>
          </div>
        </div>
      </div>
    </n-spin>

    <n-modal v-model:show="showCreateModal" preset="dialog" title="创建团队">
      <n-form>
        <n-form-item label="团队名称" required>
          <n-input
            v-model:value="createForm.name"
            placeholder="请输入团队名称"
            maxlength="100"
            show-count
          />
        </n-form-item>
        <n-form-item label="团队描述">
          <n-input
            v-model:value="createForm.description"
            type="textarea"
            placeholder="请输入团队描述（可选）"
            :rows="3"
          />
        </n-form-item>
      </n-form>
      <template #action>
        <n-button @click="showCreateModal = false">取消</n-button>
        <n-button type="primary" :loading="creating" @click="handleCreate">创建</n-button>
      </template>
    </n-modal>
  </div>
</template>

<style scoped>
.teams-view {
  min-height: 100%;
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  background: #fff;
  border-radius: 8px;
}

.team-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 16px;
}

.create-card {
  background: #fff;
  border: 2px dashed #d9d9d9;
  border-radius: 12px;
  min-height: 100px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  cursor: pointer;
  transition: all 0.2s;
}

.create-card:hover {
  border-color: #1890ff;
  background: #e6f7ff;
}

.create-card:hover .n-icon {
  color: #1890ff !important;
}

.create-text {
  color: #999;
  font-size: 14px;
}

.create-card:hover .create-text {
  color: #1890ff;
}

.team-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px;
  background: #fff;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid #f0f0f0;
}

.team-card:hover {
  transform: translateX(4px);
  box-shadow: 0 4px 12px rgba(24, 144, 255, 0.15);
  border-color: #1890ff;
}

.team-avatar {
  flex-shrink: 0;
  width: 56px;
  height: 56px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  font-weight: 600;
}

.team-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.team-name {
  font-size: 16px;
  font-weight: 600;
  color: #333;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.team-desc {
  color: #666;
  font-size: 13px;
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.team-footer {
  font-size: 12px;
  color: #999;
}
</style>
