import { describe, it, expect, vi, beforeEach } from 'vitest'
import {
  getErrorMessage,
  createTask,
  getTasks,
  getTask,
  updateTask,
  deleteTask,
  reorderTasks,
  createComment,
  getComments,
  updateComment,
  deleteComment,
  createTaskItem,
  updateTaskItem,
  deleteTaskItem,
  batchUpdateTaskItems,
  reorderTaskItems,
  uploadTaskImage,
  getTaskImageSignedUrl,
  batchGetTaskImageSignedUrls,
  deleteTaskImage,
  uploadCommentAttachment,
  getAttachmentSignedUrl,
  batchGetAttachmentSignedUrls,
  batchUploadCommentAttachments,
  deleteAttachment,
} from '@/api/task'
import request from '@/api/request'

// Mock request
vi.mock('@/api/request', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
  },
}))

describe('task API', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('getErrorMessage', () => {
    it('should return detail from response', () => {
      const error = { response: { data: { detail: 'Error detail' } } }
      expect(getErrorMessage(error, 'default')).toBe('Error detail')
    })

    it('should return message from response', () => {
      const error = { response: { data: { message: 'Error message' } } }
      expect(getErrorMessage(error, 'default')).toBe('Error message')
    })

    it('should return default message when no error data', () => {
      const error = {}
      expect(getErrorMessage(error, 'default')).toBe('default')
    })
  })

  describe('Task CRUD', () => {
    it('should create task', async () => {
      vi.mocked(request.post).mockResolvedValue({ data: { id: 1 } })
      await createTask(1, { title: 'Test', list_id: 1 })
      expect(request.post).toHaveBeenCalledWith('/boards/1/tasks', { title: 'Test', list_id: 1 })
    })

    it('should get tasks', async () => {
      vi.mocked(request.get).mockResolvedValue({ data: [] })
      await getTasks(1)
      expect(request.get).toHaveBeenCalledWith('/boards/1/tasks')
    })

    it('should get task', async () => {
      vi.mocked(request.get).mockResolvedValue({ data: { id: 1 } })
      await getTask(1, 2)
      expect(request.get).toHaveBeenCalledWith('/boards/1/tasks/2')
    })

    it('should update task', async () => {
      vi.mocked(request.put).mockResolvedValue({ data: { id: 1 } })
      await updateTask(1, 2, { title: 'Updated' })
      expect(request.put).toHaveBeenCalledWith('/boards/1/tasks/2', { title: 'Updated' })
    })

    it('should delete task', async () => {
      vi.mocked(request.delete).mockResolvedValue({ data: null })
      await deleteTask(1, 2)
      expect(request.delete).toHaveBeenCalledWith('/boards/1/tasks/2')
    })

    it('should reorder tasks', async () => {
      vi.mocked(request.put).mockResolvedValue({ data: [] })
      await reorderTasks(1, { items: [{ id: 1, list_id: 1, position: 0 }] })
      expect(request.put).toHaveBeenCalledWith('/boards/1/tasks/reorder', { items: [{ id: 1, list_id: 1, position: 0 }] })
    })
  })

  describe('Comment CRUD', () => {
    it('should create comment', async () => {
      vi.mocked(request.post).mockResolvedValue({ data: { id: 1 } })
      await createComment(1, { content: 'Test comment' })
      expect(request.post).toHaveBeenCalledWith('/tasks/1/comments', { content: 'Test comment' })
    })

    it('should get comments', async () => {
      vi.mocked(request.get).mockResolvedValue({ data: [] })
      await getComments(1)
      expect(request.get).toHaveBeenCalledWith('/tasks/1/comments')
    })

    it('should update comment', async () => {
      vi.mocked(request.put).mockResolvedValue({ data: { id: 1 } })
      await updateComment(1, 2, { content: 'Updated' })
      expect(request.put).toHaveBeenCalledWith('/tasks/1/comments/2', { content: 'Updated' })
    })

    it('should delete comment', async () => {
      vi.mocked(request.delete).mockResolvedValue({ data: null })
      await deleteComment(1, 2)
      expect(request.delete).toHaveBeenCalledWith('/tasks/1/comments/2')
    })
  })

  describe('TaskItem CRUD', () => {
    it('should create task item', async () => {
      vi.mocked(request.post).mockResolvedValue({ data: { id: 1 } })
      await createTaskItem(1, { title: 'Sub task' })
      expect(request.post).toHaveBeenCalledWith('/tasks/1/items', { title: 'Sub task' })
    })

    it('should update task item', async () => {
      vi.mocked(request.put).mockResolvedValue({ data: { id: 1 } })
      await updateTaskItem(1, 2, { completed: true })
      expect(request.put).toHaveBeenCalledWith('/tasks/1/items/2', { completed: true })
    })

    it('should delete task item', async () => {
      vi.mocked(request.delete).mockResolvedValue({ data: null })
      await deleteTaskItem(1, 2)
      expect(request.delete).toHaveBeenCalledWith('/tasks/1/items/2')
    })

    it('should batch update task items', async () => {
      vi.mocked(request.put).mockResolvedValue({ data: [] })
      await batchUpdateTaskItems(1, true)
      expect(request.put).toHaveBeenCalledWith('/tasks/1/items/batch?completed=true')
    })

    it('should reorder task items', async () => {
      vi.mocked(request.put).mockResolvedValue({ data: [] })
      await reorderTaskItems(1, { items: [{ id: 1, position: 0 }] })
      expect(request.put).toHaveBeenCalledWith('/tasks/1/items/reorder', { items: [{ id: 1, position: 0 }] })
    })
  })

  describe('Task Images', () => {
    it('should upload task image', async () => {
      vi.mocked(request.post).mockResolvedValue({ data: { id: 1 } })
      const file = new File(['test'], 'image.jpg', { type: 'image/jpeg' })
      await uploadTaskImage(1, file)
      expect(request.post).toHaveBeenCalledWith(
        '/tasks/1/images',
        expect.any(FormData),
        { headers: { 'Content-Type': 'multipart/form-data' } }
      )
    })

    it('should get task image signed url', async () => {
      vi.mocked(request.get).mockResolvedValue({ data: { url: 'signed-url', expires_at: 123 } })
      await getTaskImageSignedUrl(1)
      expect(request.get).toHaveBeenCalledWith('/task-images/1/sign')
    })

    it('should batch get task image signed urls', async () => {
      vi.mocked(request.post).mockResolvedValue({ data: { success: [], failed: [] } })
      await batchGetTaskImageSignedUrls([1, 2, 3])
      expect(request.post).toHaveBeenCalledWith('/task-images/batch-sign', [1, 2, 3])
    })

    it('should delete task image', async () => {
      vi.mocked(request.delete).mockResolvedValue({ data: null })
      await deleteTaskImage(1)
      expect(request.delete).toHaveBeenCalledWith('/task-images/1')
    })
  })

  describe('Attachments', () => {
    it('should upload comment attachment', async () => {
      vi.mocked(request.post).mockResolvedValue({ data: { id: 1 } })
      const file = new File(['test'], 'doc.pdf', { type: 'application/pdf' })
      await uploadCommentAttachment(1, file)
      expect(request.post).toHaveBeenCalledWith(
        '/comments/1/attachments',
        expect.any(FormData),
        { headers: { 'Content-Type': 'multipart/form-data' } }
      )
    })

    it('should get attachment signed url', async () => {
      vi.mocked(request.get).mockResolvedValue({ data: { url: 'signed-url', expires_at: 123 } })
      await getAttachmentSignedUrl(1)
      expect(request.get).toHaveBeenCalledWith('/attachments/1/sign')
    })

    it('should batch get attachment signed urls', async () => {
      vi.mocked(request.post).mockResolvedValue({ data: { success: [], failed: [] } })
      await batchGetAttachmentSignedUrls([1, 2])
      expect(request.post).toHaveBeenCalledWith('/attachments/batch-sign', [1, 2])
    })

    it('should batch upload comment attachments', async () => {
      vi.mocked(request.post).mockResolvedValue({ data: [] })
      const files = [
        new File(['test1'], 'doc1.pdf', { type: 'application/pdf' }),
        new File(['test2'], 'doc2.pdf', { type: 'application/pdf' }),
      ]
      await batchUploadCommentAttachments(1, files)
      expect(request.post).toHaveBeenCalledWith(
        '/comments/1/attachments/batch',
        expect.any(FormData),
        { headers: { 'Content-Type': 'multipart/form-data' } }
      )
    })

    it('should delete attachment', async () => {
      vi.mocked(request.delete).mockResolvedValue({ data: null })
      await deleteAttachment(1)
      expect(request.delete).toHaveBeenCalledWith('/attachments/1')
    })
  })
})
