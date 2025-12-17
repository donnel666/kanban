<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useMessage, useDialog } from 'naive-ui'
import { useBoardStore } from '@/stores/board'
import { useUserStore } from '@/stores/user'
import { useTeamStore } from '@/stores/team'
import { getErrorMessage, type BoardList } from '@/api/board'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const boardStore = useBoardStore()
const userStore = useUserStore()
const teamStore = useTeamStore()

const boardId = computed(() => Number(route.params.id))

// 编辑看板弹窗
const showEditModal = ref(false)
const editForm = ref({ name: '', description: '' })
const editing = ref(false)

// 创建列表弹窗
const showCreateListModal = ref(false)
const createListForm = ref({ name: '' })
const creatingList = ref(false)

// 编辑列表弹窗
const showEditListModal = ref(false)
const editListForm = ref({ id: 0, name: '' })
const editingList = ref(false)

// 判断用户是否是团队管理员
const isAdmin = computed(() => {
  if (!boardStore.currentBoard) return false
  const membership = teamStore.currentMembers.find(m => m.user_id === userStore.userInfo?.id)
  return membership?.role === 'admin'
})

function goBack() {
  router.push('/boards')
}

async function loadData() {
  try {
    await boardStore.fetchBoardDetail(boardId.value)
    // 加载看板的列表
    await boardStore.fetchLists(boardId.value)
    // 加载团队成员信息（用于权限判断）
    if (boardStore.currentBoard) {
      await teamStore.fetchMembers(boardStore.currentBoard.team_id)
    }
  } catch (error) {
    const err = error as { response?: { status?: number } }
    if (err.response?.status === 403 || err.response?.status === 404) {
      message.error(getErrorMessage(error, '无法访问此看板'))
      router.push('/boards')
    } else {
      message.error(getErrorMessage(error, '加载看板数据失败'))
    }
  }
}

onMounted(() => {
  loadData()
})

onUnmounted(() => {
  boardStore.clearCurrentBoard()
})

watch(boardId, () => {
  loadData()
})

// ==================== 看板操作 ====================

function openEditModal() {
  if (!boardStore.currentBoard) return
  editForm.value = {
    name: boardStore.currentBoard.name,
    description: boardStore.currentBoard.description || ''
  }
  showEditModal.value = true
}

async function handleSaveEdit() {
  if (!editForm.value.name.trim()) {
    message.warning('请输入看板名称')
    return
  }
  editing.value = true
  try {
    await boardStore.editBoard(boardId.value, {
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

function handleDeleteBoard() {
  dialog.warning({
    title: '确认删除',
    content: '删除看板后，所有列表将被清除，此操作不可恢复。确定要删除吗？',
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await boardStore.removeBoard(boardId.value)
        message.success('删除成功')
        router.push('/boards')
      } catch (error) {
        message.error(getErrorMessage(error, '删除失败'))
      }
    }
  })
}

// ==================== 列表操作 ====================

function openCreateListModal() {
  createListForm.value = { name: '' }
  showCreateListModal.value = true
}

async function handleCreateList() {
  if (!createListForm.value.name.trim()) {
    message.warning('请输入列表名称')
    return
  }
  creatingList.value = true
  try {
    await boardStore.addList(boardId.value, {
      name: createListForm.value.name.trim()
    })
    message.success('创建成功')
    showCreateListModal.value = false
  } catch (error) {
    message.error(getErrorMessage(error, '创建失败'))
  } finally {
    creatingList.value = false
  }
}

function openEditListModal(list: BoardList) {
  editListForm.value = { id: list.id, name: list.name }
  showEditListModal.value = true
}

async function handleSaveList() {
  if (!editListForm.value.name.trim()) {
    message.warning('请输入列表名称')
    return
  }
  editingList.value = true
  try {
    await boardStore.editList(boardId.value, editListForm.value.id, {
      name: editListForm.value.name.trim()
    })
    message.success('保存成功')
    showEditListModal.value = false
  } catch (error) {
    message.error(getErrorMessage(error, '保存失败'))
  } finally {
    editingList.value = false
  }
}

function handleDeleteList(list: BoardList) {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除列表"${list.name}"吗？`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await boardStore.removeList(boardId.value, list.id)
        message.success('删除成功')
      } catch (error) {
        message.error(getErrorMessage(error, '删除失败'))
      }
    }
  })
}

// 移动列表位置
async function moveList(list: BoardList, direction: 'up' | 'down') {
  const lists = [...boardStore.currentLists]
  const index = lists.findIndex(l => l.id === list.id)
  if (index === -1) return

  const targetIndex = direction === 'up' ? index - 1 : index + 1
  if (targetIndex < 0 || targetIndex >= lists.length) return

  // 交换位置
  const targetList = lists[targetIndex]!
  const items = lists.map((l, i) => {
    if (i === index) {
      return { id: l.id, position: targetList.position }
    } else if (i === targetIndex) {
      return { id: l.id, position: list.position }
    }
    return { id: l.id, position: l.position }
  })

  try {
    await boardStore.reorderLists(boardId.value, { items })
    message.success('排序已更新')
  } catch (error) {
    message.error(getErrorMessage(error, '排序更新失败'))
  }
}
</script>

<template>
  <div class="board-detail">
    <n-spin :show="boardStore.boardDetailLoading">
      <div v-if="boardStore.currentBoard" class="detail-container">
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
            <n-tooltip :disabled="isAdmin">
              <template #trigger>
                <n-button :disabled="!isAdmin" @click="openEditModal">编辑</n-button>
              </template>
              需要看板管理员权限
            </n-tooltip>
            <n-tooltip :disabled="isAdmin">
              <template #trigger>
                <n-button type="error" :disabled="!isAdmin" @click="handleDeleteBoard">删除</n-button>
              </template>
              需要看板管理员权限
            </n-tooltip>
          </div>
        </div>

        <!-- 看板信息 -->
        <div class="board-info">
          <h1>{{ boardStore.currentBoard.name }}</h1>
          <p v-if="boardStore.currentBoard.description" class="desc">
            {{ boardStore.currentBoard.description }}
          </p>
          <div class="meta">
            <span>创建者: {{ boardStore.currentBoard.creator.display_name }}</span>
            <span>创建时间: {{ new Date(boardStore.currentBoard.created_at).toLocaleString() }}</span>
          </div>
        </div>

        <!-- 列表管理 -->
        <div class="lists-section">
          <div class="section-header">
            <span>列表管理 ({{ boardStore.currentLists.length }})</span>
            <n-button type="primary" size="small" @click="openCreateListModal">
              添加列表
            </n-button>
          </div>
          <n-spin :show="boardStore.listsLoading">
            <div v-if="boardStore.currentLists.length === 0" class="empty-lists">
              <n-empty description="暂无列表，点击上方按钮添加" />
            </div>
            <n-table v-else :bordered="false" :single-line="false">
              <thead>
                <tr>
                  <th style="width: 60px">排序</th>
                  <th>列表名称</th>
                  <th>创建时间</th>
                  <th style="width: 160px">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(list, index) in boardStore.currentLists" :key="list.id">
                  <td>
                    <div class="sort-buttons">
                      <n-button
                        text
                        size="tiny"
                        :disabled="index === 0"
                        @click="moveList(list, 'up')"
                      >↑</n-button>
                      <n-button
                        text
                        size="tiny"
                        :disabled="index === boardStore.currentLists.length - 1"
                        @click="moveList(list, 'down')"
                      >↓</n-button>
                    </div>
                  </td>
                  <td>{{ list.name }}</td>
                  <td>{{ new Date(list.created_at).toLocaleString() }}</td>
                  <td>
                    <n-space>
                      <n-button text size="small" @click="openEditListModal(list)">编辑</n-button>
                      <n-button text type="error" size="small" @click="handleDeleteList(list)">删除</n-button>
                    </n-space>
                  </td>
                </tr>
              </tbody>
            </n-table>
          </n-spin>
        </div>
      </div>
    </n-spin>

    <!-- 编辑看板弹窗 -->
    <n-modal v-model:show="showEditModal" preset="dialog" title="编辑看板">
      <n-form>
        <n-form-item label="看板名称" required>
          <n-input
            v-model:value="editForm.name"
            placeholder="请输入看板名称"
            maxlength="100"
            show-count
          />
        </n-form-item>
        <n-form-item label="看板描述">
          <n-input
            v-model:value="editForm.description"
            type="textarea"
            placeholder="请输入看板描述（可选）"
            :rows="3"
          />
        </n-form-item>
      </n-form>
      <template #action>
        <n-button @click="showEditModal = false">取消</n-button>
        <n-button type="primary" :loading="editing" @click="handleSaveEdit">保存</n-button>
      </template>
    </n-modal>

    <!-- 创建列表弹窗 -->
    <n-modal v-model:show="showCreateListModal" preset="dialog" title="添加列表">
      <n-form>
        <n-form-item label="列表名称" required>
          <n-input
            v-model:value="createListForm.name"
            placeholder="请输入列表名称，如：待办、进行中、已完成"
            maxlength="100"
            show-count
          />
        </n-form-item>
      </n-form>
      <template #action>
        <n-button @click="showCreateListModal = false">取消</n-button>
        <n-button type="primary" :loading="creatingList" @click="handleCreateList">创建</n-button>
      </template>
    </n-modal>

    <!-- 编辑列表弹窗 -->
    <n-modal v-model:show="showEditListModal" preset="dialog" title="编辑列表">
      <n-form>
        <n-form-item label="列表名称" required>
          <n-input
            v-model:value="editListForm.name"
            placeholder="请输入列表名称"
            maxlength="100"
            show-count
          />
        </n-form-item>
      </n-form>
      <template #action>
        <n-button @click="showEditListModal = false">取消</n-button>
        <n-button type="primary" :loading="editingList" @click="handleSaveList">保存</n-button>
      </template>
    </n-modal>
  </div>
</template>

<style scoped>
.board-detail {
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

.board-info {
  padding: 20px;
  border-bottom: 1px solid #f0f0f0;
}

.board-info h1 {
  margin: 0 0 8px;
  font-size: 20px;
}

.board-info .desc {
  margin: 0 0 12px;
  color: #666;
}

.board-info .meta {
  display: flex;
  gap: 24px;
  color: #999;
  font-size: 13px;
}

.lists-section {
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

.empty-lists {
  padding: 40px 0;
}

.sort-buttons {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
</style>
