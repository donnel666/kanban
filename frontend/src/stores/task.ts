import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import {
  type TaskWithRelations,
  type CommentWithUser,
  getTasks,
  getTask,
  createTask,
  updateTask,
  deleteTask,
  reorderTasks,
  getComments,
  createComment,
  deleteComment,
  updateComment,
  createTaskItem,
  updateTaskItem,
  deleteTaskItem,
  batchUpdateTaskItems,
  reorderTaskItems,
  type CreateTaskParams,
  type UpdateTaskParams,
  type ReorderTasksParams,
  type CreateCommentParams,
  type CreateTaskItemParams,
  type UpdateTaskItemParams,
  type ReorderTaskItemsParams,
} from '@/api/task'
import { useResourceStore } from './resource'

export const useTaskStore = defineStore('task', () => {
  const resourceStore = useResourceStore()
  // 当前看板的任务列表
  const tasks = ref<TaskWithRelations[]>([])

  // 当前选中的任务
  const currentTask = ref<TaskWithRelations | null>(null)

  // 当前任务的评论
  const currentComments = ref<CommentWithUser[]>([])

  // 加载状态
  const tasksLoading = ref(false)
  const taskDetailLoading = ref(false)
  const commentsLoading = ref(false)

  // 优先级权重（高优先级排前面）
  const priorityWeight: Record<string, number> = {
    high: 0,
    medium: 1,
    low: 2,
    none: 3,
  }

  // 已开启自定义排序的泳道列表（拖拽后记录）
  const customOrderListsKey = 'board_custom_order_lists'
  const customOrderLists = ref<number[]>([])

  // 初始化自定义排序列表
  if (typeof window !== 'undefined') {
    try {
      const saved = localStorage.getItem(customOrderListsKey)
      if (saved) {
        const parsed = JSON.parse(saved)
        if (Array.isArray(parsed)) {
          customOrderLists.value = parsed
            .map(id => Number(id))
            .filter(id => Number.isFinite(id))
        }
      }
    } catch {
      customOrderLists.value = []
    }
  }

  function persistCustomOrderLists() {
    if (typeof window === 'undefined') return
    localStorage.setItem(customOrderListsKey, JSON.stringify(customOrderLists.value))
  }

  function markCustomOrder(listId: number) {
    if (!customOrderLists.value.includes(listId)) {
      customOrderLists.value.push(listId)
      persistCustomOrderLists()
    }
  }

  // 按列表ID分组的任务
  const tasksByList = computed(() => {
    const grouped: Record<number, TaskWithRelations[]> = {}
    for (const task of tasks.value) {
      const listId = task.list_id
      if (!grouped[listId]) {
        grouped[listId] = []
      }
      grouped[listId]!.push(task)
    }
    // 排序规则：
    // 未完成：已超时优先 -> 若泳道有拖拽记录则按 position；否则按优先级(高→低) + 创建时间(新→旧)
    // 已完成：按完成时间(新→旧)
    const sortedGrouped: Record<number, TaskWithRelations[]> = {}
    const now = Date.now()
    
    // 判断任务是否超时
    const isOverdue = (task: TaskWithRelations): boolean => {
      if (!task.due_date) return false
      return new Date(task.due_date).getTime() < now
    }
    
    // 按优先级+创建时间排序
    const sortByPriorityAndTime = (a: TaskWithRelations, b: TaskWithRelations): number => {
      const priorityDiff = (priorityWeight[a.priority] ?? 1) - (priorityWeight[b.priority] ?? 1)
      if (priorityDiff !== 0) return priorityDiff
      const timeA = new Date(a.created_at).getTime()
      const timeB = new Date(b.created_at).getTime()
      return timeB - timeA
    }
    
    for (const listId in grouped) {
      const tasksInList = grouped[listId] || []
      const hasCustomOrder = customOrderLists.value.includes(Number(listId))
      
      // 分离未完成任务为：已超时和未超时
      const incompleteAll = tasksInList.filter(t => !t.completed)
      const overdueTasks = incompleteAll.filter(isOverdue).sort(sortByPriorityAndTime)
      const normalTasks = incompleteAll.filter(t => !isOverdue(t)).sort((a, b) => {
        if (hasCustomOrder) {
          return a.position - b.position
        }
        return sortByPriorityAndTime(a, b)
      })
      
      // 已超时的在前，未超时的在后
      const incompleteTasks = [...overdueTasks, ...normalTasks]
      const completedTasks = tasksInList
        .filter(t => t.completed)
        .sort((a, b) => {
          const timeA = new Date(a.completed_at as string).getTime()
          const timeB = new Date(b.completed_at as string).getTime()
          return timeB - timeA
        })
      sortedGrouped[Number(listId)] = [...incompleteTasks, ...completedTasks]
    }
    return sortedGrouped
  })

  // ==================== 任务操作 ====================

  // 获取任务列表
  async function fetchTasks(boardId: number) {
    tasksLoading.value = true
    try {
      const res = await getTasks(boardId)
      tasks.value = res.data.data
      return res.data.data
    } finally {
      tasksLoading.value = false
    }
  }

  // 获取任务详情
  async function fetchTask(boardId: number, taskId: number) {
    taskDetailLoading.value = true
    try {
      const res = await getTask(boardId, taskId)
      currentTask.value = res.data.data
      return res.data.data
    } finally {
      taskDetailLoading.value = false
    }
  }

  // 创建任务
  async function addTask(boardId: number, params: CreateTaskParams) {
    const res = await createTask(boardId, params)
    const newTask = res.data.data
    tasks.value.push(newTask)
    return newTask
  }

  // 更新任务
  async function editTask(boardId: number, taskId: number, params: UpdateTaskParams) {
    const res = await updateTask(boardId, taskId, params)
    const updatedTask = res.data.data
    // 更新本地状态
    const index = tasks.value.findIndex(t => t.id === taskId)
    if (index !== -1) {
      tasks.value[index] = updatedTask
    }
    // 更新当前任务
    if (currentTask.value?.id === taskId) {
      currentTask.value = updatedTask
    }
    return updatedTask
  }

  // 删除任务
  async function removeTask(boardId: number, taskId: number) {
    await deleteTask(boardId, taskId)
    // 从列表中移除
    tasks.value = tasks.value.filter(t => t.id !== taskId)
    // 清除当前任务
    if (currentTask.value?.id === taskId) {
      currentTask.value = null
      currentComments.value = []
    }
  }

  // 批量排序任务
  async function reorderTaskList(boardId: number, params: ReorderTasksParams) {
    const res = await reorderTasks(boardId, params)
    // 不替换整个数组，只更新被移动任务的position，避免视觉闪烁
    const updatedTasks = res.data.data
    const touchedLists = new Set<number>()
    for (const updatedTask of updatedTasks) {
      const existingTask = tasks.value.find(t => t.id === updatedTask.id)
      if (existingTask) {
        existingTask.list_id = updatedTask.list_id
        existingTask.position = updatedTask.position
        touchedLists.add(updatedTask.list_id)
      }
    }
    touchedLists.forEach(id => markCustomOrder(id))
    return updatedTasks
  }

  // 本地移动任务（乐观更新，用于拖拽预览）
  function moveTaskLocal(taskId: number, newListId: number, newPosition: number) {
    const task = tasks.value.find(t => t.id === taskId)
    if (task) {
      task.list_id = newListId
      task.position = newPosition
      markCustomOrder(newListId)
    }
  }

  // ==================== 评论操作 ====================

  // 获取评论列表
  async function fetchComments(taskId: number) {
    commentsLoading.value = true
    try {
      const res = await getComments(taskId)
      const comments = res.data.data
      // 自动缓存附件URL（后端返回的签名URL）
      resourceStore.cacheAttachmentsFromComments(comments)
      currentComments.value = comments
      return comments
    } finally {
      commentsLoading.value = false
    }
  }

  // 添加评论
  async function addComment(taskId: number, params: CreateCommentParams) {
    const res = await createComment(taskId, params)
    const comment = res.data.data
    // 缓存新评论的附件URL
    resourceStore.cacheAttachmentsFromComments([comment])
    currentComments.value.push(comment)
    return comment
  }

  // 编辑评论
  async function editComment(taskId: number, commentId: number, params: CreateCommentParams) {
    const res = await updateComment(taskId, commentId, params)
    const updatedComment = res.data.data
    // 缓存更新后的附件URL
    resourceStore.cacheAttachmentsFromComments([updatedComment])
    // 更新评论列表
    const index = currentComments.value.findIndex(c => c.id === commentId)
    if (index !== -1) {
      currentComments.value[index] = updatedComment
    }
    return updatedComment
  }

  // 删除评论
  async function removeComment(taskId: number, commentId: number) {
    await deleteComment(taskId, commentId)
    currentComments.value = currentComments.value.filter(c => c.id !== commentId)
  }

  // ==================== 子任务操作 ====================

  // 创建子任务
  async function addTaskItem(taskId: number, params: CreateTaskItemParams) {
    const res = await createTaskItem(taskId, params)
    const newItem = res.data.data
    // 更新任务列表中的items
    const task = tasks.value.find(t => t.id === taskId)
    if (task) {
      task.items.push(newItem)
    }
    // 更新当前任务（重新获取以刷新日志）
    if (currentTask.value?.id === taskId) {
      await fetchTask(currentTask.value.board_id, taskId)
    }
    return newItem
  }

  // 更新子任务（切换完成状态）
  async function editTaskItem(taskId: number, itemId: number, params: UpdateTaskItemParams) {
    const res = await updateTaskItem(taskId, itemId, params)
    const updatedItem = res.data.data
    // 更新任务列表中的items
    const task = tasks.value.find(t => t.id === taskId)
    if (task) {
      const index = task.items.findIndex(i => i.id === itemId)
      if (index !== -1) {
        task.items[index] = updatedItem
        // 重排序：完成的排后面
        task.items.sort((a, b) => {
          if (a.completed !== b.completed) return a.completed ? 1 : -1
          return a.position - b.position
        })
        // 检查是否所有子任务都完成，更新completed以触发重新排序
        const allCompleted = task.items.length > 0 && task.items.every(i => i.completed)
        if (allCompleted && !task.completed) {
          task.completed = true
          task.completed_at = new Date().toISOString()
        } else if (!allCompleted && task.completed) {
          task.completed = false
          task.completed_at = null
        }
      }
      // 重新获取任务详情以更新操作记录 logs
      const taskDetail = await getTask(task.board_id, taskId)
      task.logs = taskDetail.data.data.logs
      task.completed = taskDetail.data.data.completed
      task.completed_at = taskDetail.data.data.completed_at
    }
    // 更新当前任务
    if (currentTask.value?.id === taskId) {
      const index = currentTask.value.items.findIndex(i => i.id === itemId)
      if (index !== -1) {
        currentTask.value.items[index] = updatedItem
        currentTask.value.items.sort((a, b) => {
          if (a.completed !== b.completed) return a.completed ? 1 : -1
          return a.position - b.position
        })
        // 同步更新当前任务的completed
        const allCompleted = currentTask.value.items.length > 0 && currentTask.value.items.every(i => i.completed)
        if (allCompleted && !currentTask.value.completed) {
          currentTask.value.completed = true
          currentTask.value.completed_at = new Date().toISOString()
        } else if (!allCompleted && currentTask.value.completed) {
          currentTask.value.completed = false
          currentTask.value.completed_at = null
        }
      }
      // 同步更新当前任务的 logs
      if (task) {
        currentTask.value.logs = task.logs
        currentTask.value.completed = task.completed
        currentTask.value.completed_at = task.completed_at
      }
    }
    return updatedItem
  }

  // 删除子任务
  async function removeTaskItem(taskId: number, itemId: number) {
    await deleteTaskItem(taskId, itemId)
    // 更新任务列表中的items
    const task = tasks.value.find(t => t.id === taskId)
    if (task) {
      task.items = task.items.filter(i => i.id !== itemId)
    }
    // 更新当前任务（重新获取以刷新日志）
    if (currentTask.value?.id === taskId) {
      await fetchTask(currentTask.value.board_id, taskId)
    }
  }

  // 批量更新子任务完成状态
  async function batchEditTaskItems(taskId: number, completed: boolean) {
    const res = await batchUpdateTaskItems(taskId, completed)
    const updatedItems = res.data.data
    // 更新任务列表中的items和completed
    const task = tasks.value.find(t => t.id === taskId)
    if (task) {
      task.items = updatedItems
      // 重新获取任务详情以更新操作记录 logs 和 completed
      const taskDetail = await getTask(task.board_id, taskId)
      task.logs = taskDetail.data.data.logs
      task.completed = taskDetail.data.data.completed
      task.completed_at = taskDetail.data.data.completed_at
    }
    // 更新当前任务
    if (currentTask.value?.id === taskId && task) {
      currentTask.value.items = updatedItems
      currentTask.value.logs = task.logs
      currentTask.value.completed = task.completed
      currentTask.value.completed_at = task.completed_at
    }
    return updatedItems
  }

  // 批量更新子任务排序
  async function reorderTaskItemsList(taskId: number, params: ReorderTaskItemsParams) {
    const res = await reorderTaskItems(taskId, params)
    const updatedItems = res.data.data
    // 更新任务列表中的items
    const task = tasks.value.find(t => t.id === taskId)
    if (task) {
      task.items = updatedItems
    }
    // 更新当前任务（重新获取以刷新日志）
    if (currentTask.value?.id === taskId) {
      await fetchTask(currentTask.value.board_id, taskId)
    }
    return updatedItems
  }

  // ==================== 工具方法 ====================

  // 清除当前任务状态
  function clearCurrentTask() {
    currentTask.value = null
    currentComments.value = []
  }

  // 清除所有状态
  function clearAll() {
    tasks.value = []
    currentTask.value = null
    currentComments.value = []
  }

  return {
    // 状态
    tasks,
    currentTask,
    currentComments,
    tasksLoading,
    taskDetailLoading,
    commentsLoading,
    tasksByList,
    // 任务操作
    fetchTasks,
    fetchTask,
    addTask,
    editTask,
    removeTask,
    reorderTaskList,
    moveTaskLocal,
    // 评论操作
    fetchComments,
    addComment,
    editComment,
    removeComment,
    // 子任务操作
    addTaskItem,
    editTaskItem,
    removeTaskItem,
    batchEditTaskItems,
    toggleAllItems: batchEditTaskItems,
    reorderTaskItemsList,
    // 工具方法
    clearCurrentTask,
    clearAll,
  }
})
