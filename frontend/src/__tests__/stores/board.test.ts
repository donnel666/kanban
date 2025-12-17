/**
 * 看板Store测试
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useBoardStore } from '@/stores/board'

// Mock API模块
vi.mock('@/api/board', () => ({
  getBoards: vi.fn(),
  getBoard: vi.fn(),
  getBoardLists: vi.fn(),
  createBoard: vi.fn(),
  updateBoard: vi.fn(),
  deleteBoard: vi.fn(),
  createBoardList: vi.fn(),
  updateBoardList: vi.fn(),
  deleteBoardList: vi.fn(),
  reorderBoardLists: vi.fn()
}))

import * as boardApi from '@/api/board'

describe('useBoardStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('初始状态', () => {
    it('boards初始为空数组', () => {
      const store = useBoardStore()
      expect(store.boards).toEqual([])
    })

    it('currentBoard初始为null', () => {
      const store = useBoardStore()
      expect(store.currentBoard).toBeNull()
    })

    it('currentLists初始为空数组', () => {
      const store = useBoardStore()
      expect(store.currentLists).toEqual([])
    })

    it('loading相关状态初始为false', () => {
      const store = useBoardStore()
      expect(store.boardsLoading).toBe(false)
      expect(store.boardDetailLoading).toBe(false)
      expect(store.listsLoading).toBe(false)
    })
  })

  describe('fetchBoards', () => {
    it('成功获取看板列表', async () => {
      const mockBoards = [
        { id: 1, name: '看板1', team_id: 1 },
        { id: 2, name: '看板2', team_id: 1 }
      ]
      vi.mocked(boardApi.getBoards).mockResolvedValue({
        data: { code: 0, message: 'ok', data: mockBoards }
      } as any)

      const store = useBoardStore()
      await store.fetchBoards()

      expect(store.boards).toEqual(mockBoards)
      expect(store.boardsLoading).toBe(false)
    })

    it('获取时设置loading状态', async () => {
      vi.mocked(boardApi.getBoards).mockImplementation(() => 
        new Promise(resolve => setTimeout(() => 
          resolve({ data: { code: 0, data: [] } } as any), 100
        ))
      )

      const store = useBoardStore()
      const promise = store.fetchBoards()
      
      expect(store.boardsLoading).toBe(true)
      await promise
      expect(store.boardsLoading).toBe(false)
    })
  })

  describe('fetchBoardDetail', () => {
    it('成功获取看板详情', async () => {
      const mockBoard = { id: 1, name: '测试看板', team_id: 1 }
      vi.mocked(boardApi.getBoard).mockResolvedValue({
        data: { code: 0, message: 'ok', data: mockBoard }
      } as any)

      const store = useBoardStore()
      const result = await store.fetchBoardDetail(1)

      expect(result).toEqual(mockBoard)
      expect(store.currentBoard).toEqual(mockBoard)
    })
  })

  describe('fetchLists', () => {
    it('成功获取列表', async () => {
      const mockLists = [
        { id: 1, name: '待办', position: 1 },
        { id: 2, name: '进行中', position: 2 }
      ]
      vi.mocked(boardApi.getBoardLists).mockResolvedValue({
        data: { code: 0, message: 'ok', data: mockLists }
      } as any)

      const store = useBoardStore()
      const result = await store.fetchLists(1)

      expect(result).toEqual(mockLists)
      expect(store.currentLists).toEqual(mockLists)
    })
  })

  describe('addBoard', () => {
    it('成功创建看板并添加到列表', async () => {
      const newBoard = { id: 3, name: '新看板', team_id: 1 }
      vi.mocked(boardApi.createBoard).mockResolvedValue({
        data: { code: 0, message: '创建成功', data: newBoard }
      } as any)

      const store = useBoardStore()
      const result = await store.addBoard({ name: '新看板', team_id: 1 })

      expect(result).toEqual(newBoard)
      expect(store.boards[0]).toEqual(newBoard)
    })
  })

  describe('editBoard', () => {
    it('成功更新看板', async () => {
      const updatedBoard = { id: 1, name: '更新后', description: '新描述', updated_at: '2024-01-01' }
      vi.mocked(boardApi.updateBoard).mockResolvedValue({
        data: { code: 0, message: '更新成功', data: updatedBoard }
      } as any)

      const store = useBoardStore()
      // 设置当前看板
      store.currentBoard = { id: 1, name: '原名', team_id: 1 } as any
      store.boards = [{ id: 1, name: '原名', team_id: 1 }] as any

      await store.editBoard(1, { name: '更新后' })

      expect(store.currentBoard?.name).toBe('更新后')
    })
  })

  describe('removeBoard', () => {
    it('成功删除看板并从列表移除', async () => {
      vi.mocked(boardApi.deleteBoard).mockResolvedValue({
        data: { code: 0, message: '删除成功' }
      } as any)

      const store = useBoardStore()
      store.boards = [
        { id: 1, name: '看板1' },
        { id: 2, name: '看板2' }
      ] as any
      store.currentBoard = { id: 1, name: '看板1' } as any

      await store.removeBoard(1)

      expect(store.boards.length).toBe(1)
      expect(store.boards[0].id).toBe(2)
      expect(store.currentBoard).toBeNull()
    })
  })

  describe('clearCurrentBoard', () => {
    it('清除当前看板状态', () => {
      const store = useBoardStore()
      store.currentBoard = { id: 1, name: '测试' } as any
      store.currentLists = [{ id: 1, name: '列表' }] as any

      store.clearCurrentBoard()

      expect(store.currentBoard).toBeNull()
      expect(store.currentLists).toEqual([])
    })
  })

  describe('列表操作', () => {
    it('addList创建新列表', async () => {
      const newList = { id: 1, name: '新列表', board_id: 1, position: 0 }
      vi.mocked(boardApi.createBoardList).mockResolvedValue({
        data: { code: 0, data: newList }
      } as any)

      const store = useBoardStore()
      store.currentLists = []
      
      await store.addList(1, { name: '新列表' })

      expect(store.currentLists.length).toBe(1)
      expect(store.currentLists[0].name).toBe('新列表')
    })

    it('editList更新列表', async () => {
      const updatedList = { id: 1, name: '更新后', board_id: 1, position: 0 }
      vi.mocked(boardApi.updateBoardList).mockResolvedValue({
        data: { code: 0, data: updatedList }
      } as any)

      const store = useBoardStore()
      store.currentLists = [{ id: 1, name: '原名', board_id: 1, position: 0 }] as any
      
      await store.editList(1, 1, { name: '更新后' })

      expect(store.currentLists[0].name).toBe('更新后')
    })

    it('removeList删除列表', async () => {
      vi.mocked(boardApi.deleteBoardList).mockResolvedValue({
        data: { code: 0 }
      } as any)

      const store = useBoardStore()
      store.currentLists = [
        { id: 1, name: '列表1', position: 0 },
        { id: 2, name: '列表2', position: 1 }
      ] as any
      
      await store.removeList(1, 1)

      expect(store.currentLists.length).toBe(1)
      expect(store.currentLists[0].id).toBe(2)
    })

    it('reorderLists重排序列表', async () => {
      const reorderedLists = [
        { id: 2, name: '列表2', position: 0 },
        { id: 1, name: '列表1', position: 1 }
      ]
      vi.mocked(boardApi.reorderBoardLists).mockResolvedValue({
        data: { code: 0, data: reorderedLists }
      } as any)

      const store = useBoardStore()
      store.currentLists = [
        { id: 1, name: '列表1', position: 0 },
        { id: 2, name: '列表2', position: 1 }
      ] as any
      
      await store.reorderLists(1, { items: [{ id: 2, position: 0 }, { id: 1, position: 1 }] })

      expect(store.currentLists).toEqual(reorderedLists)
    })

    it('updateListLocal本地更新列表顺序', () => {
      const store = useBoardStore()
      store.currentLists = [
        { id: 1, name: '列表1', position: 0 },
        { id: 2, name: '列表2', position: 1 }
      ] as any
      
      store.updateListLocal([
        { id: 2, name: '列表2', position: 0 },
        { id: 1, name: '列表1', position: 1 }
      ] as any)

      expect(store.currentLists[0].id).toBe(2)
      expect(store.currentLists[1].id).toBe(1)
    })
  })
})
