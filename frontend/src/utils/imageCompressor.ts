/**
 * 图片压缩工具
 * 通过调整尺寸和格式转换实现压缩
 * - PNG/WebP 保持原格式（可能有透明通道）
 * - 其他格式转换为 JPEG（质量 0.92）
 * - 如果压缩后更大则返回原文件
 */

export interface CompressOptions {
  /** 最大宽度，默认 1920 */
  maxWidth?: number
  /** 最大高度，默认 1080 */
  maxHeight?: number
  /** 超过此大小才压缩（字节），默认 500KB */
  minSizeToCompress?: number
}

const DEFAULT_OPTIONS: Required<CompressOptions> = {
  maxWidth: 1920,
  maxHeight: 1080,
  minSizeToCompress: 500 * 1024, // 500KB
}

/**
 * 无损压缩图片文件
 * 只通过缩小尺寸来减小文件大小，保持最高质量
 * @param file 原始图片文件
 * @param options 压缩选项
 * @returns 压缩后的文件，如果不需要压缩则返回原文件
 */
export async function compressImage(
  file: File,
  options: CompressOptions = {}
): Promise<File> {
  const opts = { ...DEFAULT_OPTIONS, ...options }

  // 非图片文件直接返回
  if (!file.type.startsWith('image/')) {
    return file
  }

  // GIF 不压缩（会丢失动画）
  if (file.type === 'image/gif') {
    return file
  }

  // 小于阈值不压缩
  if (file.size < opts.minSizeToCompress) {
    return file
  }

  return new Promise((resolve) => {
    const img = new Image()
    const url = URL.createObjectURL(file)

    img.onload = () => {
      URL.revokeObjectURL(url)

      // 计算缩放后的尺寸
      let { width, height } = img

      // 只有超过最大尺寸才缩放
      if (width > opts.maxWidth || height > opts.maxHeight) {
        const aspectRatio = width / height

        if (width / opts.maxWidth > height / opts.maxHeight) {
          width = opts.maxWidth
          height = Math.round(width / aspectRatio)
        } else {
          height = opts.maxHeight
          width = Math.round(height * aspectRatio)
        }
      } else {
        // 尺寸没超过限制，不需要压缩
        resolve(file)
        return
      }

      // 创建 canvas
      const canvas = document.createElement('canvas')
      canvas.width = width
      canvas.height = height

      const ctx = canvas.getContext('2d')
      if (!ctx) {
        resolve(file)
        return
      }

      // 使用高质量缩放
      ctx.imageSmoothingEnabled = true
      ctx.imageSmoothingQuality = 'high'

      // 绘制图片
      ctx.drawImage(img, 0, 0, width, height)

      // PNG 和 WebP 保持原格式（可能有透明通道），其他用高质量 JPEG
      const outputType = (file.type === 'image/png' || file.type === 'image/webp')
        ? file.type
        : 'image/jpeg'
      // JPEG 和 WebP 使用 0.92 质量（接近无损但文件更小，避免1.0可能产生更大文件）
      const quality = outputType === 'image/png' ? undefined : 0.92

      canvas.toBlob(
        (blob) => {
          if (!blob) {
            resolve(file)
            return
          }

          // 如果压缩后反而更大，返回原文件
          if (blob.size >= file.size) {
            resolve(file)
            return
          }

          const compressedFile = new File([blob], file.name, {
            type: outputType,
            lastModified: Date.now(),
          })

          resolve(compressedFile)
        },
        outputType,
        quality
      )
    }

    img.onerror = () => {
      URL.revokeObjectURL(url)
      resolve(file)
    }

    img.src = url
  })
}

/**
 * 格式化文件大小
 */
export function formatSize(bytes: number): string {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / 1024 / 1024).toFixed(1) + ' MB'
}
