<script setup lang="ts">
import { ref } from 'vue'
import { NUpload, NButton, NSpace, NTooltip, useMessage, type UploadFileInfo } from 'naive-ui'
import { uploadCommentAttachment, deleteAttachment, type Attachment } from '@/api/task'
import { compressImage, formatSize } from '@/utils/imageCompressor'
import { useResourceStore } from '@/stores/resource'
import ImageWithSkeleton from './ImageWithSkeleton.vue'

const resourceStore = useResourceStore()

const props = defineProps<{
  commentId: number
  attachments: Attachment[]
  disabled?: boolean
}>()

const emit = defineEmits<{
  'update:attachments': [value: Attachment[]]
  refresh: []
}>()

const message = useMessage()
const uploading = ref(false)
const deletingId = ref<number | null>(null)

// 判断是否为图片
function isImage(contentType: string): boolean {
  return contentType.startsWith('image/')
}

// 上传文件
async function handleUpload({ file }: { file: UploadFileInfo }) {
  if (!file.file || props.disabled) return

  uploading.value = true
  try {
    // 如果是图片，先压缩（无损，只缩小尺寸）
    let fileToUpload = file.file
    if (file.file.type.startsWith('image/')) {
      fileToUpload = await compressImage(file.file, {
        maxWidth: 1920,
        maxHeight: 1080,
      })
    }

    const response = await uploadCommentAttachment(props.commentId, fileToUpload)
    const newAttachment = response.data.data
    emit('update:attachments', [...props.attachments, newAttachment])
    emit('refresh')
    message.success('上传成功')
  } catch (error) {
    message.error('上传失败')
    console.error('上传失败:', error)
  } finally {
    uploading.value = false
  }
}

// 删除附件
async function handleDelete(attachmentId: number) {
  if (deletingId.value !== null) return // 防止重复点击
  deletingId.value = attachmentId
  try {
    await deleteAttachment(attachmentId)
    const newAttachments = props.attachments.filter(a => a.id !== attachmentId)
    emit('update:attachments', newAttachments)
    emit('refresh')
    message.success('删除成功')
  } catch (error) {
    message.error('删除失败')
    console.error('删除失败:', error)
  } finally {
    deletingId.value = null
  }
}

// 获取附件 URL（同步，用于模板）
function getUrl(attachment: Attachment): string {
  if (!isImage(attachment.content_type)) return ''
  return resourceStore.getCachedAttachmentUrl(attachment.id)
}

// 下载附件（使用 fetch + Blob 确保跨域也能正确下载）
async function handleDownload(attachment: Attachment) {
  try {
    const url = await resourceStore.getAttachmentUrl(attachment.id)
    // 使用 fetch 获取文件内容，确保跨域情况下也能正确下载
    const response = await fetch(url)
    if (!response.ok) {
      throw new Error('下载失败')
    }
    const blob = await response.blob()
    const blobUrl = URL.createObjectURL(blob)

    const link = document.createElement('a')
    link.href = blobUrl
    link.download = attachment.filename
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)

    // 释放 Blob URL
    URL.revokeObjectURL(blobUrl)
  } catch (error) {
    message.error('下载失败')
    console.error('下载失败:', error)
  }
}
</script>

<template>
  <div class="attachment-upload">
    <!-- 已上传的附件列表 -->
    <div v-if="attachments.length > 0" class="attachments-list">
      <div
        v-for="attachment in attachments"
        :key="attachment.id"
        class="attachment-item"
      >
        <!-- 图片预览（使用骨架屏组件处理加载状态） -->
        <div v-if="isImage(attachment.content_type)" class="attachment-preview">
          <ImageWithSkeleton
            :src="getUrl(attachment)"
            :alt="attachment.filename"
            width="80"
            height="80"
            object-fit="cover"
            :preview-src="getUrl(attachment)"
          />
        </div>
        <!-- 文件图标 -->
        <div v-else class="attachment-file">
          <span class="file-icon"></span>
        </div>
        
        <div class="attachment-info">
          <n-tooltip trigger="hover">
            <template #trigger>
              <span class="attachment-name">{{ attachment.filename }}</span>
            </template>
            {{ attachment.filename }}
          </n-tooltip>
          <span class="attachment-size">{{ formatSize(attachment.size) }}</span>
        </div>
        
        <n-space size="small" class="attachment-actions">
          <n-button
            text
            type="primary"
            size="tiny"
            @click="handleDownload(attachment)"
          >
            下载
          </n-button>
          <n-button
            v-if="!disabled"
            text
            type="error"
            size="tiny"
            :loading="deletingId === attachment.id"
            :disabled="deletingId !== null"
            @click="handleDelete(attachment.id)"
          >
            删除
          </n-button>
        </n-space>
      </div>
    </div>

    <!-- 上传按钮 -->
    <div v-if="!disabled" class="upload-area">
      <n-upload
        :show-file-list="false"
        :custom-request="handleUpload"
        accept="image/*,.pdf,.doc,.docx,.xls,.xlsx,.zip,.rar,.txt"
      >
        <n-button size="small" :loading="uploading">
          <span class="attach-icon"></span>
          添加附件
        </n-button>
      </n-upload>
    </div>
  </div>
</template>

<style scoped>
.attachment-upload {
  width: 100%;
}

.attachments-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
  max-height: 200px;
  overflow-y: auto;
  padding: 4px;
}

.attachment-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px;
  background: #f5f5f5;
  border-radius: 4px;
  max-width: 200px;
}

.attachment-preview {
  flex-shrink: 0;
  border-radius: 4px;
  overflow: hidden;
}

.attachment-file {
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #e0e0e0;
  border-radius: 4px;
  flex-shrink: 0;
}

.file-icon {
  width: 20px;
  height: 24px;
  border: 2px solid #666;
  border-radius: 2px;
  position: relative;
}

.file-icon::before {
  content: '';
  position: absolute;
  top: -2px;
  right: -2px;
  width: 8px;
  height: 8px;
  background: #e0e0e0;
  border-left: 2px solid #666;
  border-bottom: 2px solid #666;
}

.attach-icon {
  display: inline-block;
  width: 14px;
  height: 14px;
  border: 2px solid currentColor;
  border-radius: 50% 50% 4px 4px;
  transform: rotate(-45deg);
  margin-right: 4px;
}

.attachment-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.attachment-name {
  font-size: 12px;
  color: #333;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.attachment-size {
  font-size: 11px;
  color: #999;
}

.attachment-actions {
  flex-shrink: 0;
}

.upload-area {
  margin-top: 4px;
}
</style>
