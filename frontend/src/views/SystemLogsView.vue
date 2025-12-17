<script setup lang="ts">
import { ref, h, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage, type DataTableColumns, NTag, NButton } from 'naive-ui'
import { useUserStore } from '@/stores/user'
import { getSystemLogs, type SystemLog, type LogModule, type LogAction } from '@/api/system'

const router = useRouter()
const message = useMessage()
const userStore = useUserStore()

const loading = ref(false)
const logs = ref<SystemLog[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)
const filterModule = ref<LogModule | 'all'>('all')

// 时间范围
const timeRange = ref<[number, number] | null>(null)
const timePreset = ref<string>('all')

// 模块映射
const moduleMap: Record<LogModule, string> = {
  system: '系统',
  user: '用户',
  team: '团队',
  board: '看板',
  task: '任务',
}

// 动作映射
const actionMap: Record<LogAction, { label: string; type: 'info' | 'success' | 'warning' | 'error' }> = {
  login: { label: '登录', type: 'info' },
  logout: { label: '登出', type: 'info' },
  create: { label: '创建', type: 'success' },
  update: { label: '修改', type: 'warning' },
  delete: { label: '删除', type: 'error' },
  enable: { label: '启用', type: 'success' },
  disable: { label: '禁用', type: 'error' },
  reset_password: { label: '重置密码', type: 'warning' },
  add_member: { label: '添加成员', type: 'success' },
  remove_member: { label: '移除成员', type: 'error' },
  change_role: { label: '修改角色', type: 'warning' },
}

const moduleOptions = [
  { label: '全部模块', value: 'all' },
  ...Object.entries(moduleMap).map(([value, label]) => ({ label, value }))
]

// 时间快捷选项
const timePresetOptions = [
  { label: '全部时间', value: 'all' },
  { label: '近1天', value: '1d' },
  { label: '近1周', value: '1w' },
  { label: '近1月', value: '1m' },
  { label: '自定义', value: 'custom' },
]

// 是否显示自定义时间选择器
const showCustomRange = computed(() => timePreset.value === 'custom')

const columns: DataTableColumns<SystemLog> = [
  { title: 'ID', key: 'id', width: 70 },
  {
    title: '模块',
    key: 'module',
    width: 80,
    render(row) {
      return moduleMap[row.module] || row.module
    }
  },
  {
    title: '操作',
    key: 'action',
    width: 100,
    render(row) {
      const info = actionMap[row.action] || { label: row.action, type: 'default' }
      return h(NTag, { type: info.type, size: 'small' }, { default: () => info.label })
    }
  },
  {
    title: '状态',
    key: 'status',
    width: 70,
    render(row) {
      return h(NTag, {
        type: row.status === 'success' ? 'success' : 'error',
        size: 'small'
      }, { default: () => row.status === 'success' ? '成功' : '失败' })
    }
  },
  { title: '描述', key: 'description', ellipsis: { tooltip: true } },
  { title: '操作人', key: 'operator_name', width: 100, render(row) { return row.operator_name || '-' } },
  { title: '目标', key: 'target_name', width: 120, ellipsis: { tooltip: true }, render(row) { return row.target_name || '系统' } },
  {
    title: '时间',
    key: 'created_at',
    width: 170,
    render(row) {
      return new Date(row.created_at).toLocaleString('zh-CN')
    }
  }
]

// 计算时间范围
function getTimeRange(): { start_time?: string; end_time?: string } {
  if (timePreset.value === 'custom' && timeRange.value) {
    return {
      start_time: new Date(timeRange.value[0]).toISOString(),
      end_time: new Date(timeRange.value[1]).toISOString(),
    }
  }

  if (timePreset.value && timePreset.value !== 'custom' && timePreset.value !== 'all') {
    const now = new Date()
    let start: Date

    switch (timePreset.value) {
      case '1d':
        start = new Date(now.getTime() - 24 * 60 * 60 * 1000)
        break
      case '1w':
        start = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000)
        break
      case '1m':
        start = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000)
        break
      default:
        return {}
    }

    return {
      start_time: start.toISOString(),
      end_time: now.toISOString(),
    }
  }

  return {}
}

async function fetchLogs() {
  loading.value = true
  try {
    const timeParams = getTimeRange()
    const res = await getSystemLogs({
      module: filterModule.value === 'all' ? undefined : filterModule.value,
      ...timeParams,
      limit: pageSize.value,
      offset: (page.value - 1) * pageSize.value,
    })
    logs.value = res.data.data.items
    total.value = res.data.data.total
  } catch {
    message.error('加载日志失败')
  } finally {
    loading.value = false
  }
}

function handlePageChange(p: number) {
  page.value = p
  fetchLogs()
}

function handleFilterChange() {
  page.value = 1
  fetchLogs()
}

function handleTimePresetChange(value: string) {
  timePreset.value = value
  if (value !== 'custom') {
    timeRange.value = null
    handleFilterChange()
  }
}

function handleTimeRangeChange() {
  handleFilterChange()
}

onMounted(() => {
  if (!userStore.isAdmin) {
    message.warning('无权限访问此页面')
    router.replace('/boards')
    return
  }
  fetchLogs()
})
</script>

<template>
  <div class="logs-view">
    <div class="page-header">
      <h2 class="page-title">系统日志</h2>
      <div class="header-actions">
        <n-select
          v-model:value="filterModule"
          :options="moduleOptions"
          style="width: 120px"
          @update:value="handleFilterChange"
        />
        <n-select
          v-model:value="timePreset"
          :options="timePresetOptions"
          style="width: 120px"
          @update:value="handleTimePresetChange"
        />
        <n-date-picker
          v-if="showCustomRange"
          v-model:value="timeRange"
          type="datetimerange"
          clearable
          style="width: 340px"
          @update:value="handleTimeRangeChange"
        />
        <n-button @click="fetchLogs">刷新</n-button>
      </div>
    </div>

    <n-card class="table-card">
      <n-data-table
        :columns="columns"
        :data="logs"
        :loading="loading"
        :bordered="false"
        :single-line="false"
        flex-height
        class="data-table"
      />
      <div class="pagination-wrapper">
        <n-pagination
          v-model:page="page"
          :page-count="Math.ceil(total / pageSize)"
          :page-size="pageSize"
          @update:page="handlePageChange"
        />
      </div>
    </n-card>
  </div>
</template>

<style scoped>
.logs-view {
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

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
  flex-shrink: 0;
}
</style>
