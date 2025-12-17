/**
 * 任务Store测试
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useTaskStore } from '@/stores/task'

// Mock API模块
vi.mock('@/api/task', () => ({
  getTasks: vi.fn(),
  getTask: vi.fn(),
  createTask: vi.fn(),
  updateTask: vi.fn(),
  deleteTask: vi.fn(),
  reorderTasks: vi.fn(),
  getComments: vi.fn(),
  createComment: vi.fn(),
  deleteComment: vi.fn(),
  updateComment: vi.fn(),
  createTaskItem: vi.fn(),
  updateTaskItem: vi.fn(),
  deleteTaskItem: vi.fn(),
  batchUpdateTaskItems: vi.fn(),
  reorderTaskItems: vi.fn()
}))

import * as taskApi from '@/api/task'

describe('useTaskStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('初始状态', () => {
    it('tasks初始为空数组', () => {
      const store = useTaskStore()
      expect(store.tasks).toEqual([])
    })

    it('currentTask初始为null', () => {
      const store = useTaskStore()
      expect(store.currentTask).toBeNull()
    })

    it('currentComments初始为空数组', () => {
      const store = useTaskStore()
      expect(store.currentComments).toEqual([])
    })

    it('loading状态初始为false', () => {
      const store = useTaskStore()
      expect(store.tasksLoading).toBe(false)
      expect(store.taskDetailLoading).toBe(false)
      expect(store.commentsLoading).toBe(false)
    })
  })

  describe('tasksByList计算属性', () => {
    it('正确按列表ID分组任务', () => {
      const store = useTaskStore()
      store.tasks = [
        { id: 1, list_id: 1, title: '任务1', priority: 'none', items: [], position: 0 },
        { id: 2, list_id: 1, title: '任务2', priority: 'high', items: [], position: 1 },
        { id: 3, list_id: 2, title: '任务3', priority: 'medium', items: [], position: 0 }
      ] as any

      const grouped = store.tasksByList

      expect(Object.keys(grouped)).toEqual(['1', '2'])
      expect(grouped[1].length).toBe(2)
      expect(grouped[2].length).toBe(1)
    })

    it('高优先级任务排在前面', () => {
      const store = useTaskStore()
      store.tasks = [
        { id: 1, list_id: 1, title: '低优先级', priority: 'low', items: [], position: 0 },
        { id: 2, list_id: 1, title: '高优先级', priority: 'high', items: [], position: 1 },
        { id: 3, list_id: 1, title: '中优先级', priority: 'medium', items: [], position: 2 }
      ] as any

      const grouped = store.tasksByList

      expect(grouped[1][0].priority).toBe('high')
      expect(grouped[1][1].priority).toBe('medium')
      expect(grouped[1][2].priority).toBe('low')
    })

    it('已完成任务排在最后', () => {
      const store = useTaskStore()
      store.tasks = [
        { id: 1, list_id: 1, title: '未完成', priority: 'low', items: [{ completed: false }], completed: false, position: 0 },
        { id: 2, list_id: 1, title: '已完成', priority: 'high', items: [{ completed: true }], completed: true, completed_at: '2024-01-01', position: 1 }
      ] as any

      const grouped = store.tasksByList

      expect(grouped[1][0].title).toBe('未完成')
      expect(grouped[1][1].title).toBe('已完成')
    })
  })

  describe('fetchTasks', () => {
    it('成功获取任务列表', async () => {
      const mockTasks = [
        { id: 1, title: '任务1', list_id: 1 },
        { id: 2, title: '任务2', list_id: 1 }
      ]
      vi.mocked(taskApi.getTasks).mockResolvedValue({
        data: { code: 0, data: mockTasks }
      } as any)

      const store = useTaskStore()
      const result = await store.fetchTasks(1)

      expect(result).toEqual(mockTasks)
      expect(store.tasks).toEqual(mockTasks)
    })
  })

  describe('addTask', () => {
    it('成功创建任务并添加到列表', async () => {
      const newTask = { id: 3, title: '新任务', list_id: 1 }
      vi.mocked(taskApi.createTask).mockResolvedValue({
        data: { code: 0, data: newTask }
      } as any)

      const store = useTaskStore()
      const result = await store.addTask(1, { title: '新任务', list_id: 1 })

      expect(result).toEqual(newTask)
      expect(store.tasks).toContainEqual(newTask)
    })
  })

  describe('fetchTask与排序', () => {
    it('获取任务详情并设置currentTask', async () => {
      const detail = { id: 10, title: '详情', list_id: 1 }
      vi.mocked(taskApi.getTask).mockResolvedValue({
        data: { code: 0, data: detail }
      } as any)
      const store = useTaskStore()
      const res = await store.fetchTask(1, 10)
      expect(res).toEqual(detail)
      expect(store.currentTask).toEqual(detail)
    })

    it('reorderTaskList更新位置', async () => {
      const reordered = [{ id: 1, list_id: 2, position: 3 }]
      vi.mocked(taskApi.reorderTasks).mockResolvedValue({
        data: { code: 0, data: reordered }
      } as any)
      const store = useTaskStore()
      store.tasks = [{ id: 1, list_id: 1, position: 0 }] as any
      await store.reorderTaskList(1, { items: [] })
      expect(store.tasks[0].list_id).toBe(2)
      expect(store.tasks[0].position).toBe(3)
    })
  })

  describe('editTask', () => {
    it('成功更新任务', async () => {
      const updatedTask = { id: 1, title: '更新后', list_id: 1 }
      vi.mocked(taskApi.updateTask).mockResolvedValue({
        data: { code: 0, data: updatedTask }
      } as any)

      const store = useTaskStore()
      store.tasks = [{ id: 1, title: '原标题', list_id: 1 }] as any

      await store.editTask(1, 1, { title: '更新后' })

      expect(store.tasks[0].title).toBe('更新后')
    })

    it('同时更新currentTask', async () => {
      const updatedTask = { id: 1, title: '更新后', list_id: 1 }
      vi.mocked(taskApi.updateTask).mockResolvedValue({
        data: { code: 0, data: updatedTask }
      } as any)

      const store = useTaskStore()
      store.tasks = [{ id: 1, title: '原标题', list_id: 1 }] as any
      store.currentTask = { id: 1, title: '原标题', list_id: 1 } as any

      await store.editTask(1, 1, { title: '更新后' })

      expect(store.currentTask?.title).toBe('更新后')
    })
  })

  describe('removeTask', () => {
    it('成功删除任务', async () => {
      vi.mocked(taskApi.deleteTask).mockResolvedValue({
        data: { code: 0 }
      } as any)

      const store = useTaskStore()
      store.tasks = [
        { id: 1, title: '任务1' },
        { id: 2, title: '任务2' }
      ] as any

      await store.removeTask(1, 1)

      expect(store.tasks.length).toBe(1)
      expect(store.tasks[0].id).toBe(2)
    })

    it('删除当前任务时清除currentTask', async () => {
      vi.mocked(taskApi.deleteTask).mockResolvedValue({
        data: { code: 0 }
      } as any)

      const store = useTaskStore()
      store.tasks = [{ id: 1, title: '任务1' }] as any
      store.currentTask = { id: 1, title: '任务1' } as any
      store.currentComments = [{ id: 1 }] as any

      await store.removeTask(1, 1)

      expect(store.currentTask).toBeNull()
      expect(store.currentComments).toEqual([])
    })
  })

  describe('moveTaskLocal', () => {
    it('本地移动任务到新列表', () => {
      const store = useTaskStore()
      store.tasks = [{ id: 1, list_id: 1, position: 0 }] as any

      store.moveTaskLocal(1, 2, 5)

      expect(store.tasks[0].list_id).toBe(2)
      expect(store.tasks[0].position).toBe(5)
    })
  })

  describe('评论操作', () => {
    it('fetchComments获取评论列表', async () => {
      const mockComments = [{ id: 1, content: '评论1' }]
      vi.mocked(taskApi.getComments).mockResolvedValue({
        data: { code: 0, data: mockComments }
      } as any)

      const store = useTaskStore()
      await store.fetchComments(1)

      expect(store.currentComments).toEqual(mockComments)
    })

    it('addComment添加评论', async () => {
      const newComment = { id: 2, content: '新评论' }
      vi.mocked(taskApi.createComment).mockResolvedValue({
        data: { code: 0, data: newComment }
      } as any)

      const store = useTaskStore()
      store.currentComments = [{ id: 1, content: '旧评论' }] as any

      await store.addComment(1, { content: '新评论' })

      expect(store.currentComments.length).toBe(2)
    })

    it('removeComment删除评论', async () => {
      vi.mocked(taskApi.deleteComment).mockResolvedValue({
        data: { code: 0 }
      } as any)

      const store = useTaskStore()
      store.currentComments = [
        { id: 1, content: '评论1' },
        { id: 2, content: '评论2' }
      ] as any

      await store.removeComment(1, 1)

      expect(store.currentComments.length).toBe(1)
    })
  })

  describe('子任务操作', () => {
    it('addTaskItem添加子任务', async () => {
      const newItem = { id: 1, title: '子任务', completed: false }
      vi.mocked(taskApi.createTaskItem).mockResolvedValue({
        data: { code: 0, data: newItem }
      } as any)

      const store = useTaskStore()
      store.tasks = [{ id: 1, items: [] }] as any

      await store.addTaskItem(1, { title: '子任务' })

      expect(store.tasks[0].items.length).toBe(1)
    })

    it('editTaskItem更新子任务完成状态', async () => {
      const updatedItem = { id: 1, title: '子任务', completed: true, position: 0 }
      vi.mocked(taskApi.updateTaskItem).mockResolvedValue({
        data: { code: 0, data: updatedItem }
      } as any)

      const store = useTaskStore()
      store.tasks = [{ 
        id: 1, 
        items: [{ id: 1, title: '子任务', completed: false, position: 0 }],
        completed_at: null
      }] as any
      store.currentTask = { id: 1, items: [{ id: 1, completed: false, position: 0 }], completed_at: null } as any

      await store.editTaskItem(1, 1, { completed: true })

      expect(store.tasks[0].items[0].completed).toBe(true)
      expect(store.tasks[0].completed_at).not.toBeNull()
      expect(store.currentTask?.items[0].completed).toBe(true)
    })

    it('removeTaskItem删除子任务', async () => {
      vi.mocked(taskApi.deleteTaskItem).mockResolvedValue({
        data: { code: 0 }
      } as any)

      const store = useTaskStore()
      store.tasks = [{ 
        id: 1, 
        items: [
          { id: 1, title: '子任务1' },
          { id: 2, title: '子任务2' }
        ]
      }] as any

      await store.removeTaskItem(1, 1)

      expect(store.tasks[0].items.length).toBe(1)
    })

    it('batchEditTaskItems批量更新完成状态', async () => {
      const items = [{ id: 1, completed: true }]
      vi.mocked(taskApi.batchUpdateTaskItems).mockResolvedValue({
        data: { code: 0, data: items }
      } as any)
      const store = useTaskStore()
      store.tasks = [{ id: 1, items: [{ id: 1, completed: false }], completed_at: null }] as any
      store.currentTask = { id: 1, items: [{ id: 1, completed: false }], completed_at: null } as any
      await store.batchEditTaskItems(1, true)
      expect(store.tasks[0].items[0].completed).toBe(true)
      expect(store.tasks[0].completed_at).not.toBeNull()
      expect(store.currentTask?.items[0].completed).toBe(true)
    })
  })

  describe('clearAll', () => {
    it('清除所有状态', () => {
      const store = useTaskStore()
      store.tasks = [{ id: 1 }] as any
      store.currentTask = { id: 1 } as any
      store.currentComments = [{ id: 1 }] as any

      store.clearAll()

      expect(store.tasks).toEqual([])
      expect(store.currentTask).toBeNull()
      expect(store.currentComments).toEqual([])
    })
  })

  describe('clearCurrentTask', () => {
    it('仅清除当前任务与评论', () => {
      const store = useTaskStore()
      store.currentTask = { id: 1 } as any
      store.currentComments = [{ id: 1 }] as any
      store.clearCurrentTask()
      expect(store.currentTask).toBeNull()
      expect(store.currentComments).toEqual([])
    })
  })

  describe('reorderTaskItemsList', () => {
    it('成功调用排序API并更新本地状态', async () => {
      const store = useTaskStore()
      const mockItems = [
        { id: 3, title: '子任务3', position: 1, completed: false },
        { id: 1, title: '子任务1', position: 2, completed: false },
        { id: 2, title: '子任务2', position: 3, completed: false }
      ]

      vi.mocked(taskApi.reorderTaskItems).mockResolvedValue({
        data: { code: 0, data: mockItems, message: '排序成功' }
      } as any)

      // 设置初始任务状态
      store.tasks = [{
        id: 100,
        board_id: 1,
        items: [
          { id: 1, title: '子任务1', position: 1 },
          { id: 2, title: '子任务2', position: 2 },
          { id: 3, title: '子任务3', position: 3 }
        ]
      }] as any

      // 调用排序
      const result = await store.reorderTaskItemsList(100, {
        items: [
          { id: 3, position: 1 },
          { id: 1, position: 2 },
          { id: 2, position: 3 }
        ]
      })

      // 验证 API 调用
      expect(taskApi.reorderTaskItems).toHaveBeenCalledWith(100, {
        items: [
          { id: 3, position: 1 },
          { id: 1, position: 2 },
          { id: 2, position: 3 }
        ]
      })

      // 验证返回结果
      expect(result).toEqual(mockItems)

      // 验证本地状态更新
      expect(store.tasks[0].items).toEqual(mockItems)
    })
  })
})
