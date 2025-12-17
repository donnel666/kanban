<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useMessage, useDialog } from 'naive-ui'
// @ts-ignore - draggable用于模板
import draggable from 'vuedraggable'
import { useBoardStore } from '@/stores/board'
import { useTaskStore } from '@/stores/task'
import { useTeamStore } from '@/stores/team'
import { useUserStore } from '@/stores/user'
import { usePermissionStore } from '@/stores/permission'
import { usePasswordConfirm } from '@/composables'
import { login } from '@/api/auth'
import { getErrorMessage, createTaskItem } from '@/api/task'
import type { TaskWithRelations, TaskItem, TaskPriority } from '@/api/task'
import type { BoardList } from '@/api/board'
import BoardColumn from '@/components/BoardColumn.vue'
import TaskDetailModal from '@/components/TaskDetailModal.vue'
import AddTaskModal from '@/components/AddTaskModal.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const boardStore = useBoardStore()
const taskStore = useTaskStore()
const teamStore = useTeamStore()
const userStore = useUserStore()
const permissionStore = usePermissionStore()
const { confirmWithPassword } = usePasswordConfirm()

const boardId = computed(() => Number(route.params.id))

// 自动同步配置
const SYNC_INTERVAL = 5000 // 5秒同步间隔
let syncTimer: ReturnType<typeof setInterval> | null = null

// 编辑看板弹窗
const showEditModal = ref(false)
const editForm = ref({ name: '', description: '' })
const editing = ref(false)
const deletingListId = ref<number | null>(null)
const deleteStage = ref<'initial' | 'name' | 'password'>('initial')
const deleteBoardName = ref('')
const deletePassword = ref('')
const verifyingDelete = ref(false)
const deletingBoard = ref(false)

// 看板名称校验
const isBoardNameMatched = computed(() => {
  if (!boardStore.currentBoard) return false
  return deleteBoardName.value.trim() === boardStore.currentBoard.name
})

// 创建列表
const createListForm = ref({ name: '' })
const creatingList = ref(false)

// 编辑泳道
const editingListId = ref<number | null>(null)
const editingListName = ref('')
const savingListId = ref<number | null>(null)

// 泳道拖拽排序（本地状态用于乐观更新）
const localLists = ref<BoardList[]>([])
const isDraggingList = ref(false)

// 同步 store 数据到 localLists
watch(() => boardStore.currentLists, (newLists) => {
  // 非拖拽状态下同步
  if (!isDraggingList.value) {
    localLists.value = [...newLists]
  }
}, { immediate: true, deep: true })

// 添加任务弹窗
const showAddTaskModal = ref(false)
const addTaskListId = ref<number>(0)

// 任务详情弹窗
const showTaskDetail = ref(false)
const selectedTask = computed(() => taskStore.currentTask)

// 判断用户是否有看板管理权限
const isAdmin = computed(() => {
  if (!boardStore.currentBoard) return false
  // 使用权限系统检查（canManageBoard 内部已包含 isSystemAdmin 和 isBoardOwner 检查）
  if (permissionStore.canManageBoard(boardId.value, boardStore.currentBoard.team_id)) return true
  // 兼容旧逻辑
  const membership = teamStore.currentMembers.find(m => m.user_id === userStore.userInfo?.id)
  return membership?.role === 'admin'
})

// 判断用户是否正在编辑（有弹窗打开时不自动同步）
const isEditing = computed(() => {
  return showEditModal.value || showAddTaskModal.value || showTaskDetail.value
})

// 视图模式：global（全局视图）、user（用户视图）、privileged（特权视图）
const viewMode = ref<'global' | 'user' | 'privileged'>('global')

// 兼容旧的 sortMode 逻辑
const sortMode = computed(() => viewMode.value === 'user' ? 'user' : 'global')

// 是否在特权视图（管理员可以操作看板）
const isPrivilegedView = computed(() => viewMode.value === 'privileged')

function toggleViewMode() {
  if (isAdmin.value) {
    // 管理员：全局 -> 用户 -> 特权 -> 全局
    const modes: Array<'global' | 'user' | 'privileged'> = ['global', 'user', 'privileged']
    const currentIdx = modes.indexOf(viewMode.value)
    const nextIdx = currentIdx === -1 ? 0 : (currentIdx + 1) % 3
    viewMode.value = modes[nextIdx]!
  } else {
    // 普通用户：全局 -> 用户 -> 全局
    viewMode.value = viewMode.value === 'global' ? 'user' : 'global'
  }
}

// 视图模式显示文本
const viewModeText = computed(() => {
  switch (viewMode.value) {
    case 'global': return '全局视图'
    case 'user': return '用户视图'
    case 'privileged': return '特权视图'
  }
})

// 视图模式提示文本
const viewModeTooltip = computed(() => {
  if (isAdmin.value) {
    switch (viewMode.value) {
      case 'global': return '点击切换到用户视图（负责人/参与人优先显示）'
      case 'user': return '点击切换到特权视图（可操作看板）'
      case 'privileged': return '点击切换到全局视图'
    }
  } else {
    return viewMode.value === 'global'
      ? '点击切换到用户视图（负责人/参与人优先显示）'
      : '点击切换到全局视图'
  }
})

// 团队成员列表
const teamMembers = computed(() => 
  teamStore.currentMembers.map(m => m.user)
)

// 按列表分组的任务（根据排序模式排序）
const getTasksForList = (listId: number) => {
  const tasks = taskStore.tasksByList[listId] || []
  if (sortMode.value === 'global') {
    return tasks
  }
  // 用户规则排序：负责人优先，其次参与人
  const userId = userStore.userInfo?.id
  if (!userId) return tasks
  return [...tasks].sort((a, b) => {
    const aIsAssignee = a.assignee_id === userId
    const bIsAssignee = b.assignee_id === userId
    const aIsParticipant = a.participants?.some(p => p.id === userId)
    const bIsParticipant = b.participants?.some(p => p.id === userId)
    // 负责人优先
    if (aIsAssignee && !bIsAssignee) return -1
    if (!aIsAssignee && bIsAssignee) return 1
    // 参与人其次
    if (aIsParticipant && !bIsParticipant) return -1
    if (!aIsParticipant && bIsParticipant) return 1
    return 0
  })
}

// 获取已完成任务数量
const getCompletedTasks = (listId: number) => {
  const tasks = getTasksForList(listId)
  return tasks.filter(t => t.items.length > 0 && t.items.every(i => i.completed)).length
}

function goBack() {
  router.push('/boards')
}

async function loadData() {
  try {
    // 确保权限数据已加载（解决首次加载时权限判断失败的问题）
    if (!permissionStore.loaded) {
      await permissionStore.fetchPermissions()
    }

    await boardStore.fetchBoardDetail(boardId.value)
    await Promise.all([
      boardStore.fetchLists(boardId.value),
      taskStore.fetchTasks(boardId.value),
    ])
    // 加载团队成员信息（用于权限判断和分配负责人）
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

// 静默同步任务数据（不显示加载状态，用于后台自动刷新）
async function syncTasksData() {
  // 用户正在编辑时不同步，避免打断操作
  if (isEditing.value) {
    return
  }
  try {
    await taskStore.fetchTasks(boardId.value)
  } catch (error) {
    // 静默同步失败不提示用户，避免干扰
    console.warn('任务数据同步失败:', error)
  }
}

// 启动自动同步定时器
function startSyncTimer() {
  stopSyncTimer()
  syncTimer = setInterval(syncTasksData, SYNC_INTERVAL)
}

// 停止自动同步定时器
function stopSyncTimer() {
  if (syncTimer) {
    clearInterval(syncTimer)
    syncTimer = null
  }
}

onMounted(() => {
  loadData()
  
  // 启动自动同步（5秒间隔）
  startSyncTimer()
  
  // 初始化滚动条
  nextTick(() => {
    setTimeout(() => {
      updateScrollbarSize()
      updateThumbPosition()
    }, 100)
  })
  
  // 监听窗口大小变化
  window.addEventListener('resize', handleResize)
})

// 窗口大小变化处理
function handleResize() {
  updateScrollbarSize()
  updateThumbPosition()
}

onUnmounted(() => {
  // 停止自动同步
  stopSyncTimer()
  boardStore.clearCurrentBoard()
  taskStore.clearAll()
  window.removeEventListener('resize', handleResize)
})

watch(boardId, () => {
  loadData()
  // 重启同步定时器
  startSyncTimer()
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

async function handleDeleteBoard() {
  if (deleteStage.value !== 'password') {
    message.warning('请先完成名称确认')
    return
  }
  if (!isBoardNameMatched.value) {
    message.warning('请输入正确的看板名称确认删除')
    return
  }
  if (!deletePassword.value.trim()) {
    message.warning('请输入密码')
    return
  }
  const username = userStore.userInfo?.username
  if (!username) {
    message.error('未获取到当前用户信息，请重新登录后再试')
    return
  }
  verifyingDelete.value = true
  try {
    await login({
      username,
      password: deletePassword.value.trim(),
      remember_me: false
    })
  } catch (error) {
    message.error(getErrorMessage(error, '密码验证失败'))
    verifyingDelete.value = false
    return
  }
  verifyingDelete.value = false

  dialog.warning({
    title: '确认删除',
    content: '删除看板后无法恢复，确认继续吗？',
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      deletingBoard.value = true
      try {
        await boardStore.removeBoard(boardId.value)
        message.success('删除成功')
        showEditModal.value = false
        router.push('/boards')
      } catch (error) {
        message.error(getErrorMessage(error, '删除失败'))
      } finally {
        deletingBoard.value = false
        resetDeleteForm()
      }
    }
  })
}

function startDeleteFlow() {
  resetDeleteForm()
  deleteStage.value = 'name'
}

function confirmBoardName() {
  if (!isBoardNameMatched.value) {
    message.warning('看板名称不匹配')
    return
  }
  deleteStage.value = 'password'
  message.success('看板名称已确认，请输入密码')
}

function resetDeleteForm() {
  deleteStage.value = 'initial'
  deleteBoardName.value = ''
  deletePassword.value = ''
  verifyingDelete.value = false
}

// ==================== 列表操作 ====================

// 开始编辑泳道名称
function startEditList(list: { id: number; name: string }) {
  editingListId.value = list.id
  editingListName.value = list.name
}

// 取消编辑泳道
function cancelEditList() {
  editingListId.value = null
  editingListName.value = ''
}

// 保存泳道名称
async function saveListName(listId: number) {
  const newName = editingListName.value.trim()
  if (!newName) {
    message.warning('泳道名称不能为空')
    return
  }
  const list = boardStore.currentLists.find(l => l.id === listId)
  if (list && list.name === newName) {
    cancelEditList()
    return
  }
  savingListId.value = listId
  try {
    await boardStore.editList(boardId.value, listId, { name: newName })
    message.success('保存成功')
    cancelEditList()
  } catch (error) {
    message.error(getErrorMessage(error, '保存失败'))
  } finally {
    savingListId.value = null
  }
}

// 泳道拖拽开始
function handleListDragStart() {
  isDraggingList.value = true
}

// 泳道拖拽结束，调用 API 保存排序
async function handleListDragEnd() {
  // 构建排序参数（在 API 调用前基于当前 localLists 构建）
  const items = localLists.value.map((list, idx) => ({
    id: list.id,
    position: idx + 1
  }))
  
  try {
    await boardStore.reorderLists(boardId.value, { items })
  } catch (error) {
    message.error(getErrorMessage(error, '排序保存失败'))
    // 失败时从 store 恢复
    localLists.value = [...boardStore.currentLists]
  } finally {
    // API 完成后重置标志并主动同步 localLists
    // 必须在设置 isDraggingList = false 后立即同步，否则 watcher 不会被触发
    // 这确保了当后端调整顺序时，本地状态与 store 保持一致
    isDraggingList.value = false
    localLists.value = [...boardStore.currentLists]
  }
}

async function handleCreateList() {
  if (!createListForm.value.name.trim()) {
    return
  }
  creatingList.value = true
  try {
    await boardStore.addList(boardId.value, {
      name: createListForm.value.name.trim()
    })
    createListForm.value.name = ''
    message.success('创建成功')
  } catch (error) {
    message.error(getErrorMessage(error, '创建失败'))
  } finally {
    creatingList.value = false
  }
}

// 删除泳道
function handleDeleteList(listId: number) {
  const list = boardStore.currentLists.find(l => l.id === listId)
  const tasksInList = getTasksForList(listId)
  const content = tasksInList.length > 0
    ? `泳道"${list?.name}"中有 ${tasksInList.length} 个任务，删除后任务将被一并删除。确定要删除吗？`
    : `确定要删除泳道"${list?.name}"吗？此操作不可恢复。`

  confirmWithPassword(() => {
    dialog.warning({
      title: '确认删除',
      content,
      positiveText: '删除',
      negativeText: '取消',
      onPositiveClick: async () => {
        await doDeleteList(listId)
      }
    })
  })
}

async function doDeleteList(listId: number) {
  deletingListId.value = listId
  try {
    await boardStore.removeList(boardId.value, listId)
    message.success('删除成功')
  } catch (error) {
    message.error(getErrorMessage(error, '删除失败'))
  } finally {
    deletingListId.value = null
  }
}

// ==================== 任务操作 ====================

// 打开添加任务弹窗
function handleOpenAddModal(listId: number) {
  addTaskListId.value = listId
  showAddTaskModal.value = true
}

// 提交添加任务
async function handleAddTaskSubmit(data: {
  title: string
  description: string
  priority: TaskPriority
  due_date: string
  assignee_id: number
  participant_ids: number[]
  items: string[]
}) {
  try {
    // 创建任务
    const task = await taskStore.addTask(boardId.value, {
      title: data.title,
      description: data.description || undefined,
      list_id: addTaskListId.value,
      priority: data.priority,
      due_date: data.due_date,
      assignee_id: data.assignee_id,
      participant_ids: data.participant_ids.length > 0 ? data.participant_ids : undefined,
    })
    
    // 创建子任务（直接调用 API，不触发逐个 UI 更新）
    if (data.items.length > 0 && task) {
      await Promise.all(
        data.items.map(itemTitle => createTaskItem(task.id, { title: itemTitle }))
      )
      // 所有子任务创建完成后，一次性刷新任务列表
      await taskStore.fetchTasks(boardId.value)
    }
    
    message.success('创建成功')
    showAddTaskModal.value = false
  } catch (error) {
    message.error(getErrorMessage(error, '创建任务失败'))
  }
}

// 打开编辑任务弹窗
function handleEditTask(task: TaskWithRelations) {
  taskStore.currentTask = task
  showTaskDetail.value = true
}

// 切换子任务完成状态
async function handleToggleItem(taskId: number, item: TaskItem) {
  try {
    await taskStore.editTaskItem(taskId, item.id, {
      completed: !item.completed
    })
  } catch (error) {
    message.error(getErrorMessage(error, '更新子任务失败'))
  }
}

// 全选/全取消子任务
async function handleToggleAll(taskId: number, completed: boolean) {
  try {
    await taskStore.batchEditTaskItems(taskId, completed)
  } catch (error) {
    message.error(getErrorMessage(error, '更新子任务失败'))
  }
}

// 添加子任务
async function handleAddItem(taskId: number, title: string) {
  try {
    await taskStore.addTaskItem(taskId, { title })
  } catch (error) {
    message.error(getErrorMessage(error, '添加子任务失败'))
  }
}

// 更新负责人
async function handleUpdateAssignee(taskId: number, assigneeId: number | null) {
  try {
    await taskStore.editTask(boardId.value, taskId, { assignee_id: assigneeId })
  } catch (error) {
    message.error(getErrorMessage(error, '更新负责人失败'))
  }
}

// 更新参与人
async function handleUpdateParticipants(taskId: number, participantIds: number[]) {
  try {
    await taskStore.editTask(boardId.value, taskId, { participant_ids: participantIds })
  } catch (error) {
    message.error(getErrorMessage(error, '更新参与人失败'))
  }
}

// 延期任务
async function handlePostpone(taskId: number, days: number) {
  const task = taskStore.tasks.find(t => t.id === taskId)
  if (!task) return
  
  const currentDueDate = task.due_date ? new Date(task.due_date) : new Date()
  currentDueDate.setDate(currentDueDate.getDate() + days)
  
  try {
    await taskStore.editTask(boardId.value, taskId, { 
      due_date: currentDueDate.toISOString() 
    })
    message.success(`已延期${days}天`)
  } catch (error) {
    message.error(getErrorMessage(error, '延期失败'))
  }
}

// 拖拽处理
async function handleDragChange(event: any, targetListId: number) {
  let task: TaskWithRelations
  let newIndex: number

  // 处理跨泳道移动（added事件）
  if (event.added) {
    task = event.added.element as TaskWithRelations
    newIndex = event.added.newIndex as number
    // 乐观更新：立即在本地更新状态，避免闪烁
    taskStore.moveTaskLocal(task.id, targetListId, newIndex)
  }
  // 处理同泳道内排序（moved事件）
  else if (event.moved) {
    task = event.moved.element as TaskWithRelations
    newIndex = event.moved.newIndex as number
    // 同泳道内移动，更新本地位置
    taskStore.moveTaskLocal(task.id, targetListId, newIndex)
  }
  // 其他事件（如removed）不处理
  else {
    return
  }

  // 构建reorder参数：只更新被拖动的任务
  const items = [{
    id: task.id,
    list_id: targetListId,
    position: newIndex,
  }]

  try {
    await taskStore.reorderTaskList(boardId.value, { items })
  } catch (error) {
    message.error(getErrorMessage(error, '排序失败'))
    // 重新加载数据恢复状态
    await taskStore.fetchTasks(boardId.value)
  }
}

// 关闭任务详情
function closeTaskDetail() {
  showTaskDetail.value = false
  taskStore.clearCurrentTask()
}

// 任务删除后刷新
function handleTaskDeleted() {
  // 任务已从store中删除，无需额外处理
}

// ==================== 自定义滚动条 ====================

// 泳道组件refs
const columnRefs = ref<Map<number, any>>(new Map())

// 滚动条状态
const scrollbarTrackRef = ref<HTMLElement | null>(null)
const scrollbarThumbRef = ref<HTMLElement | null>(null)
const isDragging = ref(false)
const dragStartY = ref(0)
const dragStartScrollTop = ref(0)
const thumbHeight = ref(50)
const thumbTop = ref(0)
const maxScrollTop = ref(0)
const trackHeight = ref(0)

// 设置泳道ref
function setColumnRef(listId: number, el: any) {
  if (el) {
    columnRefs.value.set(listId, el)
  } else {
    columnRefs.value.delete(listId)
  }
}

// 计算滚动条尺寸
function updateScrollbarSize() {
  let maxScroll = 0
  let maxClient = 0
  
  columnRefs.value.forEach((column) => {
    if (column && column.getScrollInfo) {
      const info = column.getScrollInfo()
      const scrollableHeight = info.scrollHeight - info.clientHeight
      if (scrollableHeight > maxScroll) {
        maxScroll = scrollableHeight
        maxClient = info.clientHeight
      }
    }
  })
  
  maxScrollTop.value = maxScroll
  
  if (scrollbarTrackRef.value) {
    trackHeight.value = scrollbarTrackRef.value.clientHeight
    // 计算滑块高度（至少30px，最多轨道高度）
    if (maxScroll > 0) {
      const ratio = maxClient / (maxClient + maxScroll)
      thumbHeight.value = Math.max(30, Math.min(trackHeight.value * ratio, trackHeight.value))
    } else {
      thumbHeight.value = trackHeight.value
    }
  }
}

// 更新滑块位置（基于当前滚动位置）
function updateThumbPosition() {
  if (maxScrollTop.value <= 0 || trackHeight.value <= 0) {
    thumbTop.value = 0
    return
  }
  
  // 获取所有泳道中的最大滚动位置
  let currentScrollTop = 0
  columnRefs.value.forEach((column) => {
    if (column && column.getScrollInfo) {
      const info = column.getScrollInfo()
      if (info.scrollTop > currentScrollTop) {
        currentScrollTop = info.scrollTop
      }
    }
  })
  
  const scrollRatio = currentScrollTop / maxScrollTop.value
  const maxThumbTop = trackHeight.value - thumbHeight.value
  thumbTop.value = scrollRatio * maxThumbTop
}

// 同步所有泳道滚动位置
function syncAllColumnsScroll(scrollTop: number) {
  columnRefs.value.forEach((column) => {
    if (column && column.setScrollTop) {
      column.setScrollTop(scrollTop)
    }
  })
}

// 滚动条拖拽开始
function handleThumbMouseDown(e: MouseEvent) {
  e.preventDefault()
  isDragging.value = true
  dragStartY.value = e.clientY
  
  // 获取当前滚动位置
  let currentScrollTop = 0
  columnRefs.value.forEach((column) => {
    if (column && column.getScrollInfo) {
      const info = column.getScrollInfo()
      if (info.scrollTop > currentScrollTop) {
        currentScrollTop = info.scrollTop
      }
    }
  })
  dragStartScrollTop.value = currentScrollTop
  
  document.addEventListener('mousemove', handleMouseMove)
  document.addEventListener('mouseup', handleMouseUp)
}

// 拖拽移动
function handleMouseMove(e: MouseEvent) {
  if (!isDragging.value) return
  
  const deltaY = e.clientY - dragStartY.value
  const maxThumbTop = trackHeight.value - thumbHeight.value
  
  if (maxThumbTop <= 0) return
  
  // 计算新的滚动位置
  const scrollDelta = (deltaY / maxThumbTop) * maxScrollTop.value
  const newScrollTop = Math.max(0, Math.min(maxScrollTop.value, dragStartScrollTop.value + scrollDelta))
  
  syncAllColumnsScroll(newScrollTop)
  updateThumbPosition()
}

// 拖拽结束
function handleMouseUp() {
  isDragging.value = false
  document.removeEventListener('mousemove', handleMouseMove)
  document.removeEventListener('mouseup', handleMouseUp)
}

// 点击轨道跳转
function handleTrackClick(e: MouseEvent) {
  if (e.target === scrollbarThumbRef.value) return
  if (!scrollbarTrackRef.value) return
  
  const rect = scrollbarTrackRef.value.getBoundingClientRect()
  const clickY = e.clientY - rect.top
  const maxThumbTop = trackHeight.value - thumbHeight.value
  
  if (maxThumbTop <= 0) return
  
  // 点击位置对应的滚动比例
  const targetThumbTop = Math.max(0, Math.min(maxThumbTop, clickY - thumbHeight.value / 2))
  const scrollRatio = targetThumbTop / maxThumbTop
  const newScrollTop = scrollRatio * maxScrollTop.value
  
  syncAllColumnsScroll(newScrollTop)
  updateThumbPosition()
}

// 鼠标滚轮同步滚动
function handleKanbanWheel(e: WheelEvent) {
  // 检查是否在泳道区域内滚动
  const target = e.target as HTMLElement
  const isInColumn = target.closest('.board-column')
  
  if (isInColumn) {
    // 让泳道自己处理滚动，然后同步滚动条位置
    nextTick(() => {
      updateThumbPosition()
    })
  }
}

// 监听任务变化，更新滚动条尺寸
watch(() => taskStore.tasks, () => {
  nextTick(() => {
    updateScrollbarSize()
    updateThumbPosition()
  })
}, { deep: true })

// 监听列表变化
watch(() => boardStore.currentLists, () => {
  nextTick(() => {
    updateScrollbarSize()
    updateThumbPosition()
  })
})


</script>

<template>
  <div class="board-kanban">
    <n-spin :show="boardStore.boardDetailLoading">
      <div v-if="boardStore.currentBoard" class="kanban-container">
        <!-- 顶部工具栏 -->
        <div class="toolbar">
          <div class="toolbar-left">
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
            <h1 class="board-title">{{ boardStore.currentBoard.name }}</h1>
          </div>
          <div class="toolbar-right">
            <n-tooltip>
              <template #trigger>
                <n-button
                  :type="viewMode === 'privileged' ? 'error' : viewMode === 'user' ? 'primary' : 'default'"
                  @click="toggleViewMode"
                >
                  {{ viewModeText }}
                </n-button>
              </template>
              {{ viewModeTooltip }}
            </n-tooltip>
            <n-tooltip :disabled="isAdmin">
              <template #trigger>
                <n-button :disabled="!isAdmin" @click="openEditModal">编辑</n-button>
              </template>
              需要看板管理员权限
            </n-tooltip>
          </div>
        </div>

        <!-- 看板主体 -->
        <div class="kanban-body" @wheel="handleKanbanWheel">
          <div class="kanban-content">
            <div class="columns-wrapper">
              <!-- 列表列 -->
              <BoardColumn
                v-for="list in boardStore.currentLists"
                :key="list.id"
                :ref="(el: any) => setColumnRef(list.id, el)"
                :list="list"
                :tasks="getTasksForList(list.id)"
                :members="teamMembers"
                :privileged-view="isPrivilegedView"
                @open-add-modal="handleOpenAddModal"
                @edit-task="handleEditTask"
                @drag-change="handleDragChange"
                @toggle-item="handleToggleItem"
                @toggle-all="handleToggleAll"
                @add-item="handleAddItem"
                @update-assignee="handleUpdateAssignee"
                @update-participants="handleUpdateParticipants"
                @postpone="handlePostpone"
              />
            </div>
            <!-- 自定义垂直滚动条 -->
            <div
              ref="scrollbarTrackRef"
              class="custom-scrollbar-track"
              @click="handleTrackClick"
            >
              <div
                ref="scrollbarThumbRef"
                class="custom-scrollbar-thumb"
                :class="{ dragging: isDragging }"
                :style="{
                  height: thumbHeight + 'px',
                  transform: 'translateY(' + thumbTop + 'px)'
                }"
                @mousedown="handleThumbMouseDown"
              />
            </div>
          </div>
        </div>
      </div>
    </n-spin>

    <!-- 编辑看板弹窗 -->
    <n-modal v-model:show="showEditModal" preset="dialog" title="编辑看板" style="width: 500px;">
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
        <n-form-item label="泳道管理">
          <div class="list-manager">
            <draggable
              v-model="localLists"
              item-key="id"
              handle=".drag-handle"
              :disabled="!isAdmin"
              ghost-class="list-item-ghost"
              @start="handleListDragStart"
              @end="handleListDragEnd"
            >
              <template #item="{ element: list }">
                <div class="list-item">
                  <!-- 拖拽手柄 -->
                  <span v-if="isAdmin" class="drag-handle" title="拖拽排序">⋮⋮</span>
                  <!-- 编辑模式 -->
                  <template v-if="editingListId === list.id">
                    <n-input
                      v-model:value="editingListName"
                      size="small"
                      placeholder="泳道名称"
                      class="list-name-input"
                      @keydown.enter="saveListName(list.id)"
                      @keydown.escape="cancelEditList"
                    />
                    <n-button
                      text
                      type="primary"
                      size="small"
                      :loading="savingListId === list.id"
                      @click="saveListName(list.id)"
                    >
                      保存
                    </n-button>
                    <n-button
                      text
                      size="small"
                      @click="cancelEditList"
                    >
                      取消
                    </n-button>
                  </template>
                  <!-- 显示模式 -->
                  <template v-else>
                    <span class="list-name" :class="{ editable: isAdmin }" @click="isAdmin && startEditList(list)">{{ list.name }}</span>
                    <span class="list-task-count">{{ getCompletedTasks(list.id) }}/{{ getTasksForList(list.id).length }}</span>
                    <n-button
                      text
                      type="primary"
                      size="small"
                      :disabled="!isAdmin"
                      @click="startEditList(list)"
                    >
                      编辑
                    </n-button>
                    <n-button
                      text
                      type="error"
                      size="small"
                      :disabled="!isAdmin"
                      :loading="deletingListId === list.id"
                      @click="handleDeleteList(list.id)"
                    >
                      删除
                    </n-button>
                  </template>
                </div>
              </template>
            </draggable>
            <div v-if="localLists.length === 0" class="no-lists">
              暂无泳道
            </div>
            <!-- 添加泳道 -->
            <div class="add-list-row">
              <n-input
                v-model:value="createListForm.name"
                placeholder="输入泳道名称..."
                size="small"
                :disabled="!isAdmin"
                @keydown.enter="isAdmin && handleCreateList()"
              />
              <n-button
                type="primary"
                size="small"
                :loading="creatingList"
                :disabled="!isAdmin || !createListForm.name.trim()"
                @click="handleCreateList"
              >
                添加
              </n-button>
            </div>
          </div>
        </n-form-item>

        <div class="danger-zone">
          <div class="danger-title">危险操作</div>
          <div v-if="deleteStage === 'initial'" class="danger-row">
            <n-tooltip :disabled="isAdmin">
              <template #trigger>
                <n-button type="error" ghost :disabled="!isAdmin" @click="startDeleteFlow">删除看板</n-button>
              </template>
              需要看板管理员权限
            </n-tooltip>
          </div>
          <div v-else-if="deleteStage === 'name'" class="danger-form">
            <div class="danger-row">
              <n-input
                v-model:value="deleteBoardName"
                placeholder="输入当前看板名称以确认"
                size="small"
              />
            </div>
            <div class="danger-actions">
              <n-button size="small" @click="resetDeleteForm">取消</n-button>
              <n-button
                type="primary"
                ghost
                size="small"
                :disabled="!isBoardNameMatched"
                @click="confirmBoardName"
              >
                确认名称
              </n-button>
            </div>
            <div class="danger-tip">
              请输入看板名称“{{ boardStore.currentBoard?.name }}”以继续删除流程。
            </div>
          </div>
          <div v-else class="danger-form">
            <div class="danger-row">
              <n-input
                v-model:value="deletePassword"
                type="password"
                placeholder="输入密码以确认删除"
                size="small"
              />
            </div>
            <div class="danger-actions">
              <n-button size="small" @click="resetDeleteForm">取消</n-button>
              <n-button
                type="error"
                ghost
                size="small"
                :loading="verifyingDelete || deletingBoard"
                :disabled="!isBoardNameMatched || !deletePassword.trim() || verifyingDelete || deletingBoard"
                @click="handleDeleteBoard"
              >
                确认删除
              </n-button>
            </div>
            <div class="danger-tip">
              请输入账户密码，验证通过后还会弹出二次确认，删除后不可恢复。
            </div>
          </div>
        </div>
      </n-form>
      <template #action>
        <n-button @click="showEditModal = false">取消</n-button>
        <n-button type="primary" :loading="editing" @click="handleSaveEdit">保存</n-button>
      </template>
    </n-modal>

    <!-- 添加任务弹窗 -->
    <AddTaskModal
      v-model:show="showAddTaskModal"
      :list-id="addTaskListId"
      :members="teamMembers"
      @submit="handleAddTaskSubmit"
    />

    <!-- 任务详情弹窗 -->
    <TaskDetailModal
      v-model:show="showTaskDetail"
      :task="selectedTask"
      :board-id="boardId"
      @close="closeTaskDetail"
      @deleted="handleTaskDeleted"
    />
  </div>
</template>

<style scoped>
.board-kanban {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.board-kanban :deep(.n-spin-container),
.board-kanban :deep(.n-spin-content) {
  height: 100%;
}

.kanban-container {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 20px;
  background: #fff;
  border-bottom: 1px solid #f0f0f0;
  flex-shrink: 0;
}

.toolbar-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.board-title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: #333;
}

.toolbar-right {
  display: flex;
  gap: 8px;
}

.kanban-body {
  flex: 1;
  overflow: hidden;
  padding: 16px;
  background: #e9ecef;
}

.kanban-content {
  display: flex;
  height: 100%;
  gap: 8px;
}

.columns-wrapper {
  display: flex;
  gap: 12px;
  flex: 1;
  height: 100%;
  overflow-x: auto;
  padding-bottom: 8px;
}

/* 自定义滚动条样式 */
.custom-scrollbar-track {
  width: 12px;
  flex-shrink: 0;
  background: rgba(0, 0, 0, 0.05);
  border-radius: 6px;
  cursor: pointer;
  position: relative;
}

.custom-scrollbar-thumb {
  position: absolute;
  top: 0;
  left: 2px;
  width: 8px;
  background: rgba(0, 0, 0, 0.2);
  border-radius: 4px;
  cursor: grab;
  transition: background 0.2s;
}

.custom-scrollbar-thumb:hover {
  background: rgba(0, 0, 0, 0.35);
}

.custom-scrollbar-thumb.dragging {
  background: rgba(0, 0, 0, 0.5);
  cursor: grabbing;
}

/* 泳道管理样式 */
.list-manager {
  width: 100%;
  border: 1px solid #e8e8e8;
  border-radius: 6px;
  overflow: hidden;
}

.list-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-bottom: 1px solid #f0f0f0;
  background: #fff;
}

.list-item:last-child {
  border-bottom: none;
}

/* 拖拽手柄 */
.drag-handle {
  cursor: grab;
  color: #999;
  font-size: 14px;
  user-select: none;
  padding: 4px 2px;
  letter-spacing: -2px;
}

.drag-handle:hover {
  color: #18a058;
}

.drag-handle:active {
  cursor: grabbing;
}

/* 拖拽时的占位样式 */
.list-item-ghost {
  opacity: 0.5;
  background: #e8f5e9;
  border: 1px dashed #18a058;
}

.list-name {
  flex: 1;
  font-weight: 500;
  color: #333;
  cursor: pointer;
}
.list-name:hover {
  color: #18a058;
}
.list-name-input {
  flex: 1;
}

.list-task-count {
  font-size: 12px;
  color: #999;
}

.no-lists {
  padding: 20px;
  text-align: center;
  color: #999;
}

.add-list-row {
  display: flex;
  gap: 8px;
  padding: 10px 12px;
  border-top: 1px solid #f0f0f0;
}

.add-list-row .n-input {
  flex: 1;
}

.danger-zone {
  margin-top: 16px;
  padding: 12px;
  border: 1px solid #ffd8d8;
  border-radius: 6px;
  background: #fff6f6;
}

.danger-title {
  font-weight: 600;
  color: #d03050;
  margin-bottom: 8px;
}

.danger-row {
  display: flex;
  gap: 8px;
  align-items: center;
}

.danger-row .n-input {
  flex: 1;
}

.danger-form {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.danger-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.danger-tip {
  margin-top: 6px;
  font-size: 12px;
  color: #d03050;
}
</style>
