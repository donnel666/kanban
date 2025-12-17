<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage } from 'naive-ui'
import { useBoardStore } from '@/stores/board'
import { useTeamStore } from '@/stores/team'
import { getErrorMessage } from '@/api/board'

defineOptions({ name: 'BoardsView' })

const router = useRouter()
const message = useMessage()
const boardStore = useBoardStore()
const teamStore = useTeamStore()

const showCreateModal = ref(false)
const createForm = ref({
  name: '',
  description: '',
  team_id: null as number | null
})
const creating = ref(false)

onMounted(async () => {
  try {
    // 同时加载团队和看板
    await Promise.all([
      teamStore.fetchTeams(),
      boardStore.fetchBoards()
    ])
  } catch (error) {
    message.error(getErrorMessage(error, '加载数据失败'))
  }
})

function openCreateModal() {
  createForm.value = { name: '', description: '', team_id: null }
  showCreateModal.value = true
}

async function handleCreate() {
  if (!createForm.value.name.trim()) {
    message.warning('请输入看板名称')
    return
  }
  if (!createForm.value.team_id) {
    message.warning('请选择所属团队')
    return
  }
  creating.value = true
  try {
    await boardStore.addBoard({
      name: createForm.value.name.trim(),
      description: createForm.value.description.trim() || undefined,
      team_id: createForm.value.team_id
    })
    message.success('创建成功')
    showCreateModal.value = false
  } catch (error) {
    message.error(getErrorMessage(error, '创建失败'))
  } finally {
    creating.value = false
  }
}

function goToBoard(boardId: number) {
  router.push(`/boards/${boardId}/kanban`)
}

// 获取团队名称
function getTeamName(teamId: number): string {
  const team = teamStore.teams.find(t => t.id === teamId)
  return team?.name || '未知团队'
}
</script>

<template>
  <div class="boards-view">
    <n-spin :show="boardStore.boardsLoading">
      <!-- 空状态 -->
      <div v-if="!boardStore.boardsLoading && boardStore.boards.length === 0" class="empty-state">
        <n-empty description="还没有任何看板">
          <template #extra>
            <n-button type="primary" @click="openCreateModal">创建看板</n-button>
          </template>
        </n-empty>
      </div>

      <!-- 看板网格 -->
      <div v-else class="board-grid">
        <!-- 创建卡片 -->
        <div class="create-card" @click="openCreateModal">
          <n-icon size="48" color="#999">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
              <path fill="currentColor" d="M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z"/>
            </svg>
          </n-icon>
          <span class="create-text">创建看板</span>
        </div>

        <!-- 看板卡片 -->
        <n-card
          v-for="board in boardStore.boards"
          :key="board.id"
          class="board-card"
          hoverable
          @click="goToBoard(board.id)"
        >
          <template #header>
            <div class="board-name">{{ board.name }}</div>
          </template>
          <div class="board-desc">{{ board.description || '暂无描述' }}</div>
          <template #footer>
            <div class="board-footer">
              <span>团队: {{ getTeamName(board.team_id) }}</span>
              <span>创建者: {{ board.creator.display_name }}</span>
            </div>
          </template>
        </n-card>
      </div>
    </n-spin>

    <n-modal v-model:show="showCreateModal" preset="dialog" title="创建看板">
      <n-form>
        <n-form-item label="所属团队" required>
          <n-select
            v-model:value="createForm.team_id"
            placeholder="请选择团队"
            :options="teamStore.teams.map(t => ({ label: t.name, value: t.id }))"
          />
        </n-form-item>
        <n-form-item label="看板名称" required>
          <n-input
            v-model:value="createForm.name"
            placeholder="请输入看板名称"
            maxlength="100"
            show-count
          />
        </n-form-item>
        <n-form-item label="看板描述">
          <n-input
            v-model:value="createForm.description"
            type="textarea"
            placeholder="请输入看板描述（可选）"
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
.boards-view {
  min-height: calc(100vh - 56px - 48px);
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  background: #fff;
  border-radius: 8px;
}

.board-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 20px;
}

.create-card {
  background: #fff;
  border: 2px dashed #d9d9d9;
  border-radius: 8px;
  min-height: 160px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  cursor: pointer;
  transition: all 0.2s;
}

.create-card:hover {
  border-color: #18a058;
  background: #f6ffed;
}

.create-card:hover .n-icon {
  color: #18a058 !important;
}

.create-text {
  color: #999;
  font-size: 14px;
}

.create-card:hover .create-text {
  color: #18a058;
}

.board-card {
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
  border-radius: 8px;
}

.board-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.board-name {
  font-size: 16px;
  font-weight: 600;
  color: #333;
}

.board-desc {
  color: #666;
  font-size: 14px;
  line-height: 1.5;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  min-height: 42px;
}

.board-footer {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  color: #999;
}
</style>
