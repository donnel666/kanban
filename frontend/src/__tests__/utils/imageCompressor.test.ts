import { describe, it, expect } from 'vitest'
import { compressImage, formatSize } from '@/utils/imageCompressor'

describe('imageCompressor', () => {
  describe('formatSize', () => {
    it('should format bytes correctly', () => {
      expect(formatSize(500)).toBe('500 B')
      expect(formatSize(1024)).toBe('1.0 KB')
      expect(formatSize(1536)).toBe('1.5 KB')
      expect(formatSize(1024 * 1024)).toBe('1.0 MB')
      expect(formatSize(1.5 * 1024 * 1024)).toBe('1.5 MB')
    })

    it('should handle edge cases', () => {
      expect(formatSize(0)).toBe('0 B')
      expect(formatSize(1023)).toBe('1023 B')
    })
  })

  describe('compressImage', () => {
    it('should return original file for non-image files', async () => {
      const file = new File(['test'], 'test.txt', { type: 'text/plain' })
      const result = await compressImage(file)
      expect(result).toBe(file)
    })

    it('should return original file for GIF images', async () => {
      const file = new File(['test'], 'test.gif', { type: 'image/gif' })
      const result = await compressImage(file)
      expect(result).toBe(file)
    })

    it('should return original file for small images', async () => {
      const smallContent = new Array(100).fill('a').join('')
      const file = new File([smallContent], 'test.jpg', { type: 'image/jpeg' })
      const result = await compressImage(file)
      expect(result).toBe(file)
    })

    it('should return original file for small images with custom threshold', async () => {
      const content = new Array(1000).fill('a').join('')
      const file = new File([content], 'test.jpg', { type: 'image/jpeg' })
      // Default threshold is 500KB, so this small file should not be compressed
      const result = await compressImage(file)
      expect(result).toBe(file)
    })
  })
})
