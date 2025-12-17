<script setup lang="ts">
import { ref, h, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage, useDialog, type DataTableColumns, NTag, NButton, NSpace, NEmpty } from 'naive-ui'
import { useUserStore } from '@/stores/user'
import { useBoardStore } from '@/stores/board'
import { usePasswordConfirm } from '@/composables'
import { getMyTeams, type TeamWithCreator } from '@/api/team'
import {
  getAllTrashItems,
  getTrashItems,
  restoreTrashItem,
  deleteTrashItem,
  emptyTrash,
  type TrashItem,
  type TrashType
} from '@/api/trash'
import { getErrorMessage, getErrorHint } from '@/api/types'
import { TRASH_TYPE_LABELS, TRASH_TYPE_COLORS } from '@/constants/trash'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const userStore = useUserStore()
const boardStore = useBoardStore()
const { confirmWithPassword, confirmWithPhraseAndPassword } = usePasswordConfirm()

const loading = ref(false)
const items = ref<TrashItem[]>([])
const teams = ref<TeamWithCreator[]>([])
const selectedTeamId = ref<number | 'all'>('all')
const filterType = ref<TrashType | 'all'>('all')

const typeOptions = [
  { label: '全部类型', value: 'all' },
  ...Object.entries(TRASH_TYPE_LABELS).map(([value, label]) => ({ label, value }))
]

const teamOptions = computed(() => [
  { label: '全部团队', value: 'all' },
  ...teams.value.map(t => ({ label: t.name, value: t.id }))
])

const columns: DataTableColumns<TrashItem> = [
  { title: 'ID', key: 'id', width: 70 },
  {
    title: '类型',
    key: 'item_type',
    width: 80,
    render(row) {
      return h(
        NTag,
        { type: TRASH_TYPE_COLORS[row.item_type], size: 'small' },
        { default: () => TRASH_TYPE_LABELS[row.item_type] }
      )
    }
  },
  {
    title: '名称',
    key: 'name',
    ellipsis: { tooltip: true },
    render(row) {
      const data = row.item_data as Record<string, string>
      return data.name || data.title || '-'
    }
  },
  { title: '删除者', key: 'deleted_by_name', width: 100 },
  {
    title: '删除时间',
    key: 'deleted_at',
    width: 170,
    render(row) {
      return new Date(row.deleted_at).toLocaleString('zh-CN')
    }
  },
  {
    title: '操作',
    key: 'actions',
    width: 150,
    render(row) {
      return h(NSpace, {}, {
        default: () => [
          h(NButton, { size: 'small', type: 'primary', onClick: () => handleRestore(row) }, { default: () => '恢复' }),
          h(NButton, { size: 'small', type: 'error', onClick: () => handleDelete(row) }, { default: () => '永久删除' })
        ]
      })
    }
  }
]

async function fetchTeams() {
  try {
    const res = await getMyTeams()
    teams.value = res.data.data
    fetchItems()
  } catch {
    message.error('加载团队失败')
  }
}

async function fetchItems() {
  loading.value = true
  try {
    const itemType = filterType.value === 'all' ? undefined : filterType.value
    const res = selectedTeamId.value === 'all'
      ? await getAllTrashItems(itemType)
      : await getTrashItems(selectedTeamId.value, itemType)
    items.value = res.data.data
  } catch {
    message.error('加载回收站失败')
  } finally {
    loading.value = false
  }
}

function handleFilterChange() {
  fetchItems()
}

async function handleRestore(item: TrashItem) {
  dialog.warning({
    title: '确认恢复',
    content: `确定要恢复此${TRASH_TYPE_LABELS[item.item_type]}吗？`,
    positiveText: '恢复',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await restoreTrashItem(item.team_id, item.id)
        message.success('恢复成功')
        fetchItems()
        // 刷新看板列表（恢复看板/泳道/任务后都可能影响看板数据）
        boardStore.fetchBoards()
      } catch (e: unknown) {
        const errorMsg = getErrorMessage(e, '恢复失败')
        const hint = getErrorHint(e)
        message.error(hint ? `${errorMsg}（${hint}）` : errorMsg)
      }
    }
  })
}

function handleDelete(item: TrashItem) {
  confirmWithPassword(() => {
    dialog.error({
      title: '永久删除',
      content: `确定要永久删除此${TRASH_TYPE_LABELS[item.item_type]}吗？此操作不可恢复！`,
      positiveText: '永久删除',
      negativeText: '取消',
      onPositiveClick: async () => {
        try {
          await deleteTrashItem(item.team_id, item.id)
          message.success('已永久删除')
          fetchItems()
        } catch (e: unknown) {
          message.error(getErrorMessage(e, '删除失败'))
        }
      }
    })
  })
}

function handleEmptyTrash() {
  if (!selectedTeamId.value || selectedTeamId.value === 'all') return
  confirmWithPhraseAndPassword('确认清空回收站', () => {
    dialog.error({
      title: '清空回收站',
      content: '确定要清空回收站吗？所有项目将被永久删除，此操作不可恢复！',
      positiveText: '清空',
      negativeText: '取消',
      onPositiveClick: async () => {
        try {
          await emptyTrash(selectedTeamId.value as number)
          message.success('回收站已清空')
          fetchItems()
        } catch (e: unknown) {
          message.error(getErrorMessage(e, '清空失败'))
        }
      }
    })
  })
}

onMounted(() => {
  if (!userStore.isAdmin) {
    message.warning('无权限访问此页面')
    router.replace('/boards')
    return
  }
  fetchTeams()
})
</script>

<template>
  <div class="trash-view">
    <div class="page-header">
      <h2 class="page-title">回收站</h2>
      <div class="header-actions">
        <n-select
          v-model:value="selectedTeamId"
          :options="teamOptions"
          placeholder="选择团队"
          style="width: 150px"
          @update:value="handleFilterChange"
        />
        <n-select
          v-model:value="filterType"
          :options="typeOptions"
          style="width: 120px"
          @update:value="handleFilterChange"
        />
        <n-button @click="fetchItems">刷新</n-button>
        <n-button type="error" :disabled="items.length === 0 || selectedTeamId === 'all'" @click="handleEmptyTrash">清空回收站</n-button>
      </div>
    </div>

    <n-card class="table-card">
      <n-empty v-if="!loading && items.length === 0" description="回收站为空" style="padding: 60px 0" />
      <n-data-table
        v-else
        :columns="columns"
        :data="items"
        :loading="loading"
        :bordered="false"
        :single-line="false"
        flex-height
        class="data-table"
      />
    </n-card>
  </div>
</template>

<style scoped>
.trash-view {
  height: calc(100vh - 56px - 48px);
  display: flex;
  flex-direction: column;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  flex-shrink: 0;
}

.page-title {
  font-size: 20px;
  font-weight: 600;
  color: #333;
  margin: 0;
}

.header-actions {
  display: flex;
  gap: 12px;
  align-items: center;
}

.table-card {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.table-card :deep(.n-card__content) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.data-table {
  flex: 1;
  min-height: 0;
}
</style>
