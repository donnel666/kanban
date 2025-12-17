<script setup lang="ts">
import { ref, computed } from 'vue'
import { NCheckbox, NPopselect, NButton, NIcon } from 'naive-ui'
import type { TaskWithRelations, TaskItem, TaskPriority } from '@/api/task'
import type { UserInfoData } from '@/api/auth'
import { usePermissionStore } from '@/stores/permission'
import { useBoardStore } from '@/stores/board'
import { useUserStore } from '@/stores/user'

const props = withDefaults(defineProps<{
  task: TaskWithRelations
  members: UserInfoData[]
  collapsed?: boolean
  privilegedView?: boolean
}>(), {
  collapsed: false,
  privilegedView: false
})

const permissionStore = usePermissionStore()
const boardStore = useBoardStore()
const userStore = useUserStore()

// 任务管理权限检查（权限冒泡）
const canManageTask = computed(() => {
  // 任务所有者
  if (permissionStore.isTaskOwner(props.task.id)) return true
  // 任务创建者
  if (props.task.creator_id === userStore.userInfo?.id) return true
  // 管理员权限需要在特权视图下才生效
  if (props.privilegedView) {
    if (permissionStore.isSystemAdmin || permissionStore.isAdmin) return true
    if (permissionStore.isBoardOwner(props.task.board_id)) return true
    const teamId = boardStore.currentBoard?.team_id
    if (teamId && permissionStore.canManageTeam(teamId)) return true
  }
  return false
})

// 任务交互权限（参与人可以添加子任务）
const canInteract = computed(() => {
  // 有任务管理权限
  if (canManageTask.value) return true
  // 是任务参与人
  const userId = userStore.userInfo?.id
  if (userId && props.task.participants?.some(p => p.id === userId)) return true
  // 是任务负责人
  if (userId && props.task.assignee_id === userId) return true
  return false
})

const emit = defineEmits<{
  edit: [task: TaskWithRelations]
  toggleItem: [taskId: number, item: TaskItem]
  toggleAll: [taskId: number, completed: boolean]
  addItem: [taskId: number, title: string]
  updateAssignee: [taskId: number, assigneeId: number | null]
  updateParticipants: [taskId: number, participantIds: number[]]
  postpone: [taskId: number, days: number]
}>()

// 添加子任务状态
const showAddItem = ref(false)
const newItemTitle = ref('')
const addItemInputRef = ref<HTMLInputElement | null>(null)

// 子任务折叠状态（已完成任务默认折叠）
const isItemsCollapsed = ref(props.collapsed)

// 优先级配置（使用颜色代替 emoji，避免在缺少彩色 emoji 字体的浏览器中显示为方框）
const priorityConfig: Record<TaskPriority, { color: string; label: string }> = {
  high: { color: '#ff4d4f', label: '高' },
  medium: { color: '#faad14', label: '中' },
  low: { color: '#52c41a', label: '低' },
  none: { color: '#d9d9d9', label: '无' },
}

// 计算完成进度
const progress = computed(() => {
  const items = props.task.items || []
  if (items.length === 0) return null
  const completed = items.filter(i => i.completed).length
  return { completed, total: items.length }
})

// 判断任务是否全部完成
const isAllCompleted = computed(() => {
  const items = props.task.items || []
  return items.length > 0 && items.every(i => i.completed)
})

// 格式化创建日期
const createdDate = computed(() => {
  const created = new Date(props.task.created_at)
  return `${created.getFullYear()}-${created.getMonth() + 1}-${created.getDate()}`
})

// 计算截止日期状态
const dueDateStatus = computed(() => {
  if (!props.task.due_date) return null
  const due = new Date(props.task.due_date)
  const now = new Date()
  const diff = Math.ceil((due.getTime() - now.getTime()) / (1000 * 60 * 60 * 24))
  
  if (diff < 0) {
    return { text: `已过期${-diff}天`, color: '#ff4d4f', type: 'overdue' }
  } else if (diff <= 3) {
    return { text: `剩余${diff}天`, color: '#faad14', type: 'urgent' }
  } else {
    return { text: `剩余${diff}天`, color: '#52c41a', type: 'normal' }
  }
})

// 判断是否过期
const isOverdue = computed(() => {
  return dueDateStatus.value?.type === 'overdue'
})

// 格式化完成日期
const completedDate = computed(() => {
  if (!props.task.completed || !props.task.completed_at) return null
  const completed = new Date(props.task.completed_at)
  return `${completed.getFullYear()}-${completed.getMonth() + 1}-${completed.getDate()}`
})

// 计算耗时天数（从创建到完成）
const durationDays = computed(() => {
  if (!props.task.completed || !props.task.completed_at) return null
  const created = new Date(props.task.created_at)
  const completed = new Date(props.task.completed_at)
  const diff = Math.ceil((completed.getTime() - created.getTime()) / (1000 * 60 * 60 * 24))
  return diff
})

// 计算预计天数（从创建到原始截止日期）
const expectedDays = computed(() => {
  // 优先使用原始截止日期，如果没有则使用当前截止日期
  const originalDue = props.task.original_due_date || props.task.due_date
  if (!originalDue) return null
  const created = new Date(props.task.created_at)
  const due = new Date(originalDue)
  return Math.ceil((due.getTime() - created.getTime()) / (1000 * 60 * 60 * 24))
})

// 判断是否延期完成（实际耗时超过原始预计）
const isDelayed = computed(() => {
  if (durationDays.value === null || expectedDays.value === null) return false
  return durationDays.value > expectedDays.value
})

// 成员选项（负责人）
const memberOptions = computed(() =>
  props.members.map(m => ({
    label: m.display_name || m.username,
    value: m.id,
  }))
)

// 参与人选项（排除已选择的负责人）
const participantMemberOptions = computed(() =>
  props.members
    .filter(m => m.id !== props.task.assignee_id)
    .map(m => ({
      label: m.display_name || m.username,
      value: m.id,
    }))
)





// 当前负责人ID
const currentAssigneeId = computed(() => props.task.assignee_id)

// 当前参与人IDs
const currentParticipantIds = computed(() => 
  props.task.participants?.map(p => p.id) || []
)

// 处理全选
function handleToggleAll() {
  emit('toggleAll', props.task.id, !isAllCompleted.value)
}

// 处理子任务勾选
function handleToggleItem(item: TaskItem) {
  emit('toggleItem', props.task.id, item)
}

// 打开添加子任务
function openAddItem(e: Event) {
  e.stopPropagation()
  showAddItem.value = true
  newItemTitle.value = ''
  setTimeout(() => {
    addItemInputRef.value?.focus()
  }, 0)
}

// 添加子任务
function handleAddItem() {
  const title = newItemTitle.value.trim()
  if (title) {
    emit('addItem', props.task.id, title)
  }
  showAddItem.value = false
  newItemTitle.value = ''
}

// 子任务输入回车
function handleItemKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter') {
    handleAddItem()
  } else if (e.key === 'Escape') {
    showAddItem.value = false
  }
}

// 更新负责人
function handleAssigneeChange(value: number | null) {
  emit('updateAssignee', props.task.id, value)
}

// 更新参与人
function handleParticipantsChange(values: number[]) {
  emit('updateParticipants', props.task.id, values)
}

// 延期
function handlePostpone(days: number) {
  emit('postpone', props.task.id, days)
}

// 打开编辑
function handleEdit(e: Event) {
  e.stopPropagation()
  emit('edit', props.task)
}

// 切换子任务折叠
function toggleItemsCollapse(e: Event) {
  e.stopPropagation()
  isItemsCollapsed.value = !isItemsCollapsed.value
}
</script>

<template>
  <div class="task-card" :class="{ completed: isAllCompleted }">
    <!-- 标题行：优先级 + 全选 + 标题 -->
    <div class="task-title-row">
      <span
        class="priority-dot"
        :title="priorityConfig[task.priority].label"
        :style="{ backgroundColor: priorityConfig[task.priority].color }"
      ></span>
      <div
        v-if="task.items && task.items.length > 0"
        class="checkbox-wrapper"
        @click.stop="canInteract && handleToggleAll()"
      >
        <NCheckbox :checked="isAllCompleted" :disabled="!canInteract" />
      </div>
      <div class="task-title" :class="{ 'completed-text': isAllCompleted }">
        {{ task.title }}
      </div>
    </div>

    <!-- 子任务列表 -->
    <div class="task-items">
      <!-- 折叠时显示摘要（仅已完成任务可折叠） -->
      <div 
        v-if="isItemsCollapsed && task.completed && task.items && task.items.length > 0" 
        class="items-collapsed-summary"
        @click="toggleItemsCollapse"
      >
        <NIcon size="12" class="expand-icon">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
            <path fill="currentColor" d="M8.59 16.59L13.17 12 8.59 7.41 10 6l6 6-6 6-1.41-1.41z"/>
          </svg>
        </NIcon>
        <span class="collapsed-text">{{ task.items.length }} 个子任务</span>
      </div>

      <!-- 展开时显示完整列表（未完成任务或已展开的已完成任务） -->
      <template v-if="!isItemsCollapsed || !task.completed">
        <!-- 折叠按钮（仅已完成任务显示） -->
        <div 
          v-if="task.completed && task.items && task.items.length > 0"
          class="collapse-toggle"
          @click="toggleItemsCollapse"
        >
          <NIcon size="12" class="collapse-icon">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
              <path fill="currentColor" d="M7.41 8.59L12 13.17l4.59-4.58L18 10l-6 6-6-6 1.41-1.41z"/>
            </svg>
          </NIcon>
          <span class="collapse-text">收起</span>
        </div>

        <div
          v-for="item in task.items"
          :key="item.id"
          class="task-item"
          @click.stop
        >
          <NCheckbox
            :checked="item.completed"
            :disabled="!canInteract"
            @update:checked="() => canInteract && handleToggleItem(item)"
          />
          <span class="item-title" :class="{ 'completed-text': item.completed }">
            {{ item.title }}
          </span>
        </div>
        
        <!-- 添加子任务行（未完成任务且有权限才显示） -->
        <div v-if="!showAddItem && !task.completed && canInteract" class="add-item-row" @click.stop="openAddItem">
          <NIcon size="14" class="add-icon">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
              <path fill="currentColor" d="M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z"/>
            </svg>
          </NIcon>
          <span class="add-text">添加子任务</span>
        </div>
        
        <!-- 添加子任务输入框 -->
        <div v-else-if="showAddItem" class="add-item-input" @click.stop>
          <input
            ref="addItemInputRef"
            v-model="newItemTitle"
            class="item-input"
            placeholder="输入子任务，回车添加"
            @keydown="handleItemKeydown"
            @blur="handleAddItem"
          />
        </div>
      </template>
    </div>

    <!-- 状态行 -->
    <div class="status-row">
      <!-- 已完成任务：显示完成日期和耗时 -->
      <template v-if="isAllCompleted">
        <span class="completed-date">完成于 {{ completedDate }}</span>
        <span 
          v-if="durationDays !== null" 
          class="duration"
          :class="{ 'duration-delayed': isDelayed }"
        >
          耗时{{ durationDays }}天<template v-if="expectedDays !== null">/{{ expectedDays }}天</template>
        </span>
      </template>
      <!-- 未完成任务：显示创建日期和截止日期状态 -->
      <template v-else>
        <span class="created-date">{{ createdDate }}</span>
        <span v-if="dueDateStatus" class="due-status" :style="{ color: dueDateStatus.color }">
          {{ dueDateStatus.text }}
        </span>
      </template>
      <span v-if="progress" class="progress-text">
        {{ progress.completed }}/{{ progress.total }}
      </span>
      <!-- 只有过期时显示延期按钮 -->
      <div v-if="isOverdue && !isAllCompleted" class="postpone-btns" @click.stop>
        <NButton text size="tiny" class="postpone-btn" :disabled="!canManageTask" @click="handlePostpone(1)">+1天</NButton>
        <NButton text size="tiny" class="postpone-btn" :disabled="!canManageTask" @click="handlePostpone(3)">+3天</NButton>
        <NButton text size="tiny" class="postpone-btn" :disabled="!canManageTask" @click="handlePostpone(7)">+1周</NButton>
      </div>
    </div>

    <!-- 底部：负责人 + 参与人 + 操作按钮 -->
    <div class="task-footer">
      <div class="people-section">
        <!-- 负责人 -->
        <NPopselect
          :value="currentAssigneeId"
          :options="memberOptions"
          trigger="click"
          :disabled="!canManageTask"
          @update:value="handleAssigneeChange"
        >
          <span class="assignee-name" :class="{ disabled: !canManageTask }" @click.stop>
            {{ task.assignee?.display_name || '选择负责人' }}
          </span>
        </NPopselect>
        
        <!-- 参与人 -->
        <NPopselect
          :value="currentParticipantIds"
          :options="participantMemberOptions"
          multiple
          trigger="click"
          :disabled="!canManageTask"
          @update:value="handleParticipantsChange"
        >
          <span class="participants-name" :class="{ disabled: !canManageTask }" @click.stop>
            {{ task.participants && task.participants.length > 0 
              ? task.participants.map(p => p.display_name).join(', ')
              : '添加参与人' }}
          </span>
        </NPopselect>
      </div>

      <!-- 编辑按钮 -->
      <NButton text size="tiny" class="edit-btn" @click="handleEdit">
        <NIcon size="14">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
            <path fill="currentColor" d="M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a.996.996 0 0 0 0-1.41l-2.34-2.34a.996.996 0 0 0-1.41 0l-1.83 1.83l3.75 3.75l1.83-1.83z"/>
          </svg>
        </NIcon>
      </NButton>
    </div>
  </div>
</template>

<style scoped>
.task-card {
  background: #fff;
  border-radius: 6px;
  padding: 10px 12px;
  margin-bottom: 8px;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.1);
  transition: box-shadow 0.2s, transform 0.2s, opacity 0.2s;
}

.task-card:hover {
  box-shadow: 0 4px 8px rgba(0, 0, 0, 0.12);
  transform: translateY(-1px);
}

.task-card.completed {
  opacity: 0.7;
  background: #f9f9f9;
}

.task-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}

.priority-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}

.checkbox-wrapper {
  cursor: pointer;
  padding: 2px;
  flex-shrink: 0;
}

.task-title {
  flex: 1;
  font-size: 14px;
  font-weight: 700;
  color: #333;
  line-height: 1.4;
  word-break: break-word;
  user-select: text;
  cursor: text;
}

.task-items :deep(.n-checkbox-box) {
  border-radius: 999px;
}

.completed-text {
  text-decoration: line-through;
  color: #999;
}

.task-items {
  display: flex;
  flex-direction: column;
  gap: 0;
  margin-bottom: 4px;
  padding-left: 20px;
}

.task-item {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  padding: 1px 4px;
  border-radius: 4px;
}

.task-item:hover {
  background: #f5f5f5;
}

.item-title {
  color: #333;
  flex: 1;
  word-break: break-word;
  user-select: text;
  cursor: text;
}

.items-collapsed-summary {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  padding: 4px;
  border-radius: 4px;
  cursor: pointer;
  color: #999;
}

.items-collapsed-summary:hover {
  background: #f5f5f5;
  color: #666;
}

.expand-icon {
  transition: transform 0.2s;
}

.collapsed-text {
  font-size: 12px;
}

.collapse-toggle {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  padding: 2px 4px;
  border-radius: 4px;
  cursor: pointer;
  color: #999;
  margin-bottom: 4px;
}

.collapse-toggle:hover {
  background: #f5f5f5;
  color: #666;
}

.collapse-icon {
  transition: transform 0.2s;
}

.collapse-text {
  font-size: 11px;
}

.add-item-row {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  padding: 4px;
  border-radius: 4px;
  cursor: pointer;
  color: #999;
}

.add-item-row:hover {
  background: #f5f5f5;
  color: #18a058;
}

.add-icon {
  flex-shrink: 0;
}

.add-text {
  font-size: 12px;
}

.add-item-input {
  padding: 4px 0;
}

.item-input {
  width: 100%;
  padding: 4px 8px;
  border: 1px solid #d9d9d9;
  border-radius: 4px;
  font-size: 13px;
  outline: none;
}

.item-input:focus {
  border-color: #18a058;
}

.status-row {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: #666;
  margin-bottom: 8px;
  padding: 4px 0;
}

.created-date {
  color: #999;
}

.completed-date {
  color: #52c41a;
}

.duration {
  color: #1890ff;
}

.duration-delayed {
  color: #ff4d4f;
  font-weight: 500;
}

.due-status {
  font-weight: 500;
}

.progress-text {
  color: #1890ff;
  font-weight: 500;
}

.postpone-btns {
  display: flex;
  gap: 4px;
  margin-left: auto;
}

.postpone-btn {
  color: #999;
  font-size: 11px;
  padding: 0 2px;
}

.postpone-btn:hover {
  color: #18a058;
}

.task-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  padding-top: 6px;
  border-top: 1px solid #f0f0f0;
}

.people-section {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
  min-width: 0;
}

.assignee-name {
  color: #333;
  font-size: 12px;
  cursor: pointer;
  flex-shrink: 0;
}

.assignee-name:hover:not(.disabled) {
  color: #18a058;
}

.assignee-name.disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.participants-name {
  color: #666;
  font-size: 11px;
  cursor: pointer;
  word-break: break-word;
}

.participants-name:hover:not(.disabled) {
  color: #18a058;
}

.participants-name.disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.edit-btn {
  color: #999;
  flex-shrink: 0;
}

.edit-btn:hover {
  color: #18a058;
}
</style>
