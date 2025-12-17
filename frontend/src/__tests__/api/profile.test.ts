import { describe, it, expect, vi, beforeEach } from 'vitest'
import { updateProfile, changePassword, uploadAvatar } from '@/api/profile'
import request from '@/api/request'

// Mock request
vi.mock('@/api/request', () => ({
  default: {
    put: vi.fn(),
    post: vi.fn(),
  },
}))

describe('profile API', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('updateProfile', () => {
    it('should call PUT /profile with display_name', async () => {
      const mockResponse = {
        data: {
          id: 1,
          username: 'testuser',
          display_name: 'New Name',
          role: 'member',
          is_active: true,
        },
      }
      vi.mocked(request.put).mockResolvedValue(mockResponse)

      const result = await updateProfile({ display_name: 'New Name' })

      expect(request.put).toHaveBeenCalledWith('/profile', { display_name: 'New Name' })
      expect(result).toEqual(mockResponse)
    })
  })

  describe('changePassword', () => {
    it('should call PUT /profile/password with passwords', async () => {
      const mockResponse = { data: null }
      vi.mocked(request.put).mockResolvedValue(mockResponse)

      const result = await changePassword({
        old_password: 'oldpass',
        new_password: 'newpass',
      })

      expect(request.put).toHaveBeenCalledWith('/profile/password', {
        old_password: 'oldpass',
        new_password: 'newpass',
      })
      expect(result).toEqual(mockResponse)
    })
  })

  describe('uploadAvatar', () => {
    it('should call POST /profile/avatar with FormData', async () => {
      const mockResponse = {
        data: { avatar_url: 'https://example.com/avatar.jpg' },
      }
      vi.mocked(request.post).mockResolvedValue(mockResponse)

      const file = new File(['test'], 'avatar.jpg', { type: 'image/jpeg' })
      const result = await uploadAvatar(file)

      expect(request.post).toHaveBeenCalledWith(
        '/profile/avatar',
        expect.any(FormData),
        { headers: { 'Content-Type': 'multipart/form-data' } }
      )
      expect(result).toEqual(mockResponse)
    })

    it('should append file to FormData', async () => {
      vi.mocked(request.post).mockResolvedValue({ data: { avatar_url: '' } })

      const file = new File(['test'], 'avatar.jpg', { type: 'image/jpeg' })
      await uploadAvatar(file)

      const call = vi.mocked(request.post).mock.calls[0]
      const formData = call[1] as FormData
      expect(formData.get('file')).toBe(file)
    })
  })
})
