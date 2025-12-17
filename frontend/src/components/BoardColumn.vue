<script setup lang="ts">
import { ref, watch, computed } from 'vue'
// @ts-ignore - draggable用于模板
import draggable from 'vuedraggable'
import { NButton, NIcon } from 'naive-ui'
import type { BoardList } from '@/api/board'
import type { TaskWithRelations, TaskItem } from '@/api/task'
import type { UserInfoData } from '@/api/auth'
import TaskCard from './TaskCard.vue'
import { usePermissionStore } from '@/stores/permission'
import { useBoardStore } from '@/stores/board'
import { useUserStore } from '@/stores/user'

// 确保组件被识别
const _components = { draggable, TaskCard }
void _components

const permissionStore = usePermissionStore()
const boardStore = useBoardStore()
const userStore = useUserStore()

const props = defineProps<{
  list: BoardList
  tasks: TaskWithRelations[]
  members: UserInfoData[]
  privilegedView?: boolean
}>()

const emit = defineEmits<{
  openAddModal: [listId: number]
  editTask: [task: TaskWithRelations]
  dragChange: [event: any, targetListId: number]
  toggleItem: [taskId: number, item: TaskItem]
  toggleAll: [taskId: number, completed: boolean]
  addItem: [taskId: number, title: string]
  updateAssignee: [taskId: number, assigneeId: number | null]
  updateParticipants: [taskId: number, participantIds: number[]]
  postpone: [taskId: number, days: number]
}>()

// 任务列表滚动容器ref
const taskListRef = ref<HTMLElement | null>(null)

// 分离未完成和已完成任务（独立副本用于拖拽）
const localIncompleteTasks = ref<TaskWithRelations[]>(props.tasks.filter(t => !t.completed))
const completedTasks = computed(() => props.tasks.filter(t => t.completed))

// 缓存上一次的完成状态快照（用于检测完成状态变化）
let lastCompletedSnapshot = new Map(props.tasks.map(t => [t.id, t.completed]))

// 计算已完成任务数量
const completedCount = computed(() => {
  return props.tasks.filter(t => t.items.length > 0 && t.items.every(i => i.completed)).length
})

// 动态计算任务列表最小高度
const taskListMinHeight = computed(() => {
  const incompleteCount = localIncompleteTasks.value.length
  // 任务数超过4个时使用较大高度，否则预留已完成任务区域
  if (incompleteCount >= 4) {
    return 'calc(100vh - 200px)'
  }
  return 'calc(100vh - 410px)'
})

// 监听props变化
watch(() => props.tasks, (newTasks) => {
  const newIncompleteTasks = newTasks.filter(t => !t.completed)
  
  // 通过比较ID集合判断是否有任务增删
  const localIdSet = new Set(localIncompleteTasks.value.map(t => t.id))
  const newIdSet = new Set(newIncompleteTasks.map(t => t.id))
  const hasTaskChange = localIdSet.size !== newIdSet.size || 
    [...localIdSet].some(id => !newIdSet.has(id)) ||
    [...newIdSet].some(id => !localIdSet.has(id))
  
  if (hasTaskChange) {
    // 任务增删或完成状态变化时完全同步
    localIncompleteTasks.value = [...newIncompleteTasks]
    lastCompletedSnapshot = new Map(newTasks.map(t => [t.id, t.completed]))
    return
  }
  
  // 检查是否有任务完成状态变化（比较快照）
  const hasCompletionChange = newTasks.some(t => {
    const oldCompleted = lastCompletedSnapshot.get(t.id)
    return oldCompleted !== t.completed
  })
  
  // 检查是否有排序变化（用于视图切换场景）
  const hasSortChange = newIncompleteTasks.length === localIncompleteTasks.value.length &&
    newIncompleteTasks.some((t, i) => t.id !== localIncompleteTasks.value[i]?.id)
  
  if (hasCompletionChange || hasSortChange) {
    // 完成状态变化或排序变化时，使用新的排序顺序
    localIncompleteTasks.value = [...newIncompleteTasks]
    lastCompletedSnapshot = new Map(newTasks.map(t => [t.id, t.completed]))
  } else {
    // 只有数据变化时，更新数据但保持本地顺序（拖动场景）
    const taskMap = new Map(newIncompleteTasks.map(t => [t.id, t]))
    localIncompleteTasks.value = localIncompleteTasks.value.map(t => taskMap.get(t.id) || t)
  }
}, { deep: true })

function handleOpenAddModal() {
  emit('openAddModal', props.list.id)
}

function handleEditTask(task: TaskWithRelations) {
  emit('editTask', task)
}

function handleToggleItem(taskId: number, item: TaskItem) {
  emit('toggleItem', taskId, item)
}

function handleToggleAll(taskId: number, completed: boolean) {
  emit('toggleAll', taskId, completed)
}

function handleAddItem(taskId: number, title: string) {
  emit('addItem', taskId, title)
}

function handleUpdateAssignee(taskId: number, assigneeId: number | null) {
  emit('updateAssignee', taskId, assigneeId)
}

function handleUpdateParticipants(taskId: number, participantIds: number[]) {
  emit('updateParticipants', taskId, participantIds)
}

function handlePostpone(taskId: number, days: number) {
  emit('postpone', taskId, days)
}

function handleDragChange(event: any) {
  emit('dragChange', event, props.list.id)
}

// 检查用户是否可以与任务交互（参与人、负责人或管理权限）
function canInteractWithTask(task: TaskWithRelations): boolean {
  const userId = userStore.userInfo?.id
  // 任务所有者
  if (permissionStore.isTaskOwner(task.id)) return true
  // 任务创建者
  if (task.creator_id === userId) return true
  // 任务参与人
  if (userId && task.participants?.some(p => p.id === userId)) return true
  // 任务负责人
  if (userId && task.assignee_id === userId) return true
  // 管理员权限需要在特权视图下才生效
  if (props.privilegedView) {
    if (permissionStore.isSystemAdmin || permissionStore.isAdmin) return true
    if (permissionStore.isBoardOwner(task.board_id)) return true
    const teamId = boardStore.currentBoard?.team_id
    if (teamId && permissionStore.canManageTeam(teamId)) return true
  }
  return false
}

// 检查是否允许拖动（已完成任务或无权限禁止拖动）
function checkMove(evt: any): boolean {
  const draggedTask = evt.draggedContext?.element as TaskWithRelations
  if (!draggedTask) return false
  // 已完成任务禁止拖动
  if (draggedTask.completed) {
    return false
  }
  // 无权限禁止拖动
  if (!canInteractWithTask(draggedTask)) {
    return false
  }
  return true
}

// 获取滚动信息
function getScrollInfo() {
  if (!taskListRef.value) return { scrollTop: 0, scrollHeight: 0, clientHeight: 0 }
  return {
    scrollTop: taskListRef.value.scrollTop,
    scrollHeight: taskListRef.value.scrollHeight,
    clientHeight: taskListRef.value.clientHeight
  }
}

// 设置滚动位置
function setScrollTop(value: number) {
  if (taskListRef.value) {
    taskListRef.value.scrollTop = value
  }
}

// 暴露给父组件
defineExpose({
  taskListRef,
  getScrollInfo,
  setScrollTop
})
</script>

<template>
  <div class="board-column">
    <!-- 列表头部 -->
    <div class="column-header">
      <div class="header-left">
        <span class="column-title">{{ list.name }}</span>
        <span class="task-count">{{ completedCount }}/{{ tasks.length }}</span>
      </div>
      <n-button text size="small" class="add-btn" @click="handleOpenAddModal">
        <n-icon size="18">
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
            <path fill="currentColor" d="M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z"/>
          </svg>
        </n-icon>
      </n-button>
    </div>

    <!-- 任务区域（可拖拽） -->
    <div ref="taskListRef" class="task-list-wrapper">
      <!-- 未完成任务（可拖拽） -->
      <draggable
        :list="localIncompleteTasks"
        :group="{ name: 'tasks' }"
        :swap-threshold="0.65"
        :animation="150"
        item-key="id"
        class="task-list"
        :style="{ minHeight: taskListMinHeight }"
        ghost-class="task-ghost"
        drag-class="task-drag"
        :data-list-id="list.id"
        :move="checkMove"
        @change="handleDragChange"
      >
        <template #item="{ element }">
          <TaskCard
            :task="element"
            :members="members"
            :privileged-view="privilegedView"
            @edit="handleEditTask"
            @toggle-item="handleToggleItem"
            @toggle-all="handleToggleAll"
            @add-item="handleAddItem"
            @update-assignee="handleUpdateAssignee"
            @update-participants="handleUpdateParticipants"
            @postpone="handlePostpone"
          />
        </template>
      </draggable>

      <!-- 已完成分割线 -->
      <div v-if="completedTasks.length > 0" class="completed-divider">
        <span class="divider-line"></span>
        <span class="divider-text">已完成 {{ completedTasks.length }}</span>
        <span class="divider-line"></span>
      </div>

      <!-- 已完成任务（不可拖拽） -->
      <div v-if="completedTasks.length > 0" class="task-list completed-list">
        <TaskCard
          v-for="task in completedTasks"
          :key="task.id"
          :task="task"
          :members="members"
          :collapsed="true"
          :privileged-view="privilegedView"
          @edit="handleEditTask"
          @toggle-item="handleToggleItem"
          @toggle-all="handleToggleAll"
          @add-item="handleAddItem"
          @update-assignee="handleUpdateAssignee"
          @update-participants="handleUpdateParticipants"
          @postpone="handlePostpone"
        />
      </div>
    </div>

  </div>
</template>

<style scoped>
.board-column {
  flex: 1;
  min-width: 340px;
  background: #f4f5f7;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  max-height: 100%;
}

.column-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px;
  font-weight: 600;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.column-title {
  color: #333;
  font-size: 14px;
}

.task-count {
  background: #e4e6eb;
  color: #666;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 10px;
}

.add-btn {
  color: #666;
}

.add-btn:hover {
  color: #18a058;
}

.task-list-wrapper {
  flex: 1;
  overflow-y: auto;
  min-height: 100px;
  /* 隐藏滚动条但保留滚动功能 */
  -ms-overflow-style: none;
  scrollbar-width: none;
  /* 防止滚动穿透到页面 */
  overscroll-behavior: contain;
}

.task-list-wrapper::-webkit-scrollbar {
  display: none;
}

.task-list {
  padding: 0 8px;
  /* min-height 由 JavaScript 动态计算 */
}

.completed-list {
  min-height: auto;
}

.completed-divider {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 8px 8px;
}

.divider-line {
  flex: 1;
  height: 1px;
  background: #d9d9d9;
}

.divider-text {
  font-size: 12px;
  color: #999;
  white-space: nowrap;
}

/* 拖拽样式 */
.task-ghost {
  opacity: 0.5;
  background: #c8ebfb;
}

.task-drag {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}
</style>
