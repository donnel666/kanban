/**
 * Board API测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// Mock request模块
vi.mock('@/api/request', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn()
  }
}))

import request from '@/api/request'
import {
  getBoards,
  getBoard,
  createBoard,
  updateBoard,
  deleteBoard,
  getBoardLists,
  createBoardList,
  updateBoardList,
  deleteBoardList,
  reorderBoardLists
} from '@/api/board'

describe('Board API', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('getBoards', () => {
    it('获取所有看板', async () => {
      const mockResponse = { data: { code: 0, data: [] } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      await getBoards()

      expect(request.get).toHaveBeenCalledWith('/boards', {
        params: undefined
      })
    })

    it('按团队筛选看板', async () => {
      const mockResponse = { data: { code: 0, data: [] } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      await getBoards(1)

      expect(request.get).toHaveBeenCalledWith('/boards', {
        params: { team_id: 1 }
      })
    })
  })

  describe('getBoard', () => {
    it('获取看板详情', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      await getBoard(1)

      expect(request.get).toHaveBeenCalledWith('/boards/1')
    })
  })

  describe('createBoard', () => {
    it('创建看板', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.post).mockResolvedValue(mockResponse)

      await createBoard({ name: '测试看板', team_id: 1 })

      expect(request.post).toHaveBeenCalledWith('/boards', {
        name: '测试看板',
        team_id: 1
      })
    })
  })

  describe('updateBoard', () => {
    it('更新看板', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.put).mockResolvedValue(mockResponse)

      await updateBoard(1, { name: '新名称' })

      expect(request.put).toHaveBeenCalledWith('/boards/1', { name: '新名称' })
    })
  })

  describe('deleteBoard', () => {
    it('删除看板', async () => {
      const mockResponse = { data: { code: 0 } }
      vi.mocked(request.delete).mockResolvedValue(mockResponse)

      await deleteBoard(1)

      expect(request.delete).toHaveBeenCalledWith('/boards/1')
    })
  })

  describe('getBoardLists', () => {
    it('获取看板列表', async () => {
      const mockResponse = { data: { code: 0, data: [] } }
      vi.mocked(request.get).mockResolvedValue(mockResponse)

      await getBoardLists(1)

      expect(request.get).toHaveBeenCalledWith('/boards/1/lists')
    })
  })

  describe('createBoardList', () => {
    it('创建列表', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.post).mockResolvedValue(mockResponse)

      await createBoardList(1, { name: '待办' })

      expect(request.post).toHaveBeenCalledWith('/boards/1/lists', { name: '待办' })
    })
  })

  describe('updateBoardList', () => {
    it('更新列表', async () => {
      const mockResponse = { data: { code: 0, data: { id: 1 } } }
      vi.mocked(request.put).mockResolvedValue(mockResponse)

      await updateBoardList(1, 2, { name: '进行中' })

      expect(request.put).toHaveBeenCalledWith('/boards/1/lists/2', { name: '进行中' })
    })
  })

  describe('deleteBoardList', () => {
    it('删除列表', async () => {
      const mockResponse = { data: { code: 0 } }
      vi.mocked(request.delete).mockResolvedValue(mockResponse)

      await deleteBoardList(1, 2)

      expect(request.delete).toHaveBeenCalledWith('/boards/1/lists/2')
    })
  })

  describe('reorderBoardLists', () => {
    it('重排序列表', async () => {
      const mockResponse = { data: { code: 0, data: [] } }
      vi.mocked(request.put).mockResolvedValue(mockResponse)

      await reorderBoardLists(1, { items: [{ id: 1, position: 0 }] })

      expect(request.put).toHaveBeenCalledWith('/boards/1/lists/reorder', {
        items: [{ id: 1, position: 0 }]
      })
    })
  })
})
