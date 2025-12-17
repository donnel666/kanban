<script setup lang="ts">
import { ref, computed, watch, h, onBeforeUnmount } from 'vue'
import {
  useMessage,
  useDialog,
  NDrawer,
  NDrawerContent,
  NFormItem,
  NInput,
  NSelect,
  NDatePicker,
  NSpace,
  NButton,
  NCheckbox,
  NEmpty,
  NSpin,
  NAvatar,
  NTooltip,
  NUpload,
  NImage,
  NImageGroup,
  type UploadFileInfo
} from 'naive-ui'
// @ts-ignore - draggable用于模板
import draggable from 'vuedraggable'
import { useTaskStore } from '@/stores/task'
import { useTeamStore } from '@/stores/team'
import { useUserStore } from '@/stores/user'
import { usePermissionStore } from '@/stores/permission'
import { useBoardStore } from '@/stores/board'
import { getErrorMessage, uploadTaskImage, uploadCommentAttachment, type TaskWithRelations, type TaskPriority, type TaskItem } from '@/api/task'
import { useResourceStore } from '@/stores/resource'

const resourceStore = useResourceStore()

// 移除描述中图片URL的签名token（保存时使用稳定URL）
// 只处理我们自己的API图片URL，不修改其他内容，避免XSS风险
function stripImageTokens(html: string): string {
  if (!html) return html
  // 使用正则表达式只替换已知安全的图片URL模式
  // 匹配 src="/api/task-images/{id}?token=xxx" 或 src='/api/task-images/{id}?token=xxx'
  // 只移除查询参数，保留路径部分
  return html.replace(
    /(<img[^>]*\ssrc=["'])\/api\/task-images\/(\d+)\?[^"']*?(["'][^>]*>)/gi,
    '$1/api/task-images/$2$3'
  )
}
import RichTextEditor from './RichTextEditor.vue'
import AttachmentUpload from './AttachmentUpload.vue'
import ImageWithSkeleton from './ImageWithSkeleton.vue'

const props = defineProps<{
  show: boolean
  task: TaskWithRelations | null
  boardId: number
}>()

const emit = defineEmits<{
  'update:show': [value: boolean]
  close: []
  deleted: []
}>()

const message = useMessage()
const dialog = useDialog()
const taskStore = useTaskStore()
const teamStore = useTeamStore()
const userStore = useUserStore()
const permissionStore = usePermissionStore()
const boardStore = useBoardStore()

// 任务管理权限检查（权限冒泡：子任务→任务→看板→团队→全局）
const canManageTask = computed(() => {
  if (!props.task) return false
  // 系统管理员或普通管理员
  if (permissionStore.isSystemAdmin || permissionStore.isAdmin) return true
  // 任务所有者
  if (permissionStore.isTaskOwner(props.task.id)) return true
  // 任务创建者
  if (props.task.creator_id === userStore.userInfo?.id) return true
  // 看板所有者（权限冒泡）
  if (permissionStore.isBoardOwner(props.boardId)) return true
  // 团队管理员（权限冒泡）
  const teamId = boardStore.currentBoard?.team_id
  if (teamId && permissionStore.canManageTeam(teamId)) return true
  return false
})

// 子任务管理权限检查（包含子任务创建者）
function canManageItem(item: { id: number; creator_id: number | null }): boolean {
  // 任务级别权限（冒泡）
  if (canManageTask.value) return true
  // 子任务所有者
  if (permissionStore.isSubtaskOwner(item.id)) return true
  // 子任务创建者
  if (item.creator_id && item.creator_id === userStore.userInfo?.id) return true
  return false
}

// 任务交互权限（参与人可以添加子任务和评论）
const canInteract = computed(() => {
  if (!props.task) return false
  // 有任务管理权限
  if (canManageTask.value) return true
  // 是任务参与人
  const userId = userStore.userInfo?.id
  if (userId && props.task.participants?.some(p => p.id === userId)) return true
  // 是任务负责人
  if (userId && props.task.assignee_id === userId) return true
  return false
})

// 编辑状态
const editing = ref(false)
const editForm = ref({
  title: '',
  description: '',
  priority: 'none' as TaskPriority,
  due_date: null as number | null,
  assignee_id: null as number | null,
  participant_ids: [] as number[],
})

// 子任务
const newItemTitle = ref('')
const addingItem = ref(false)
const editingItemId = ref<number | null>(null)
const editingItemTitle = ref('')

// 子任务拖拽排序（本地状态用于乐观更新）
const localIncompleteItems = ref<TaskItem[]>([])
const isDraggingItem = ref(false)

// 已完成的子任务（不参与拖拽，固定在末尾）
const completedItems = computed(() => {
  if (!props.task) return []
  return props.task.items.filter(item => item.completed)
})

// 评论
const newComment = ref('')
const addingComment = ref(false)
const editingCommentId = ref<number | null>(null)
const editingCommentContent = ref('')
const pendingCommentFiles = ref<UploadFileInfo[]>([])

// 待上传文件的状态跟踪（用于重试）
interface PendingFileStatus {
  file: UploadFileInfo
  status: 'pending' | 'uploading' | 'success' | 'failed'
  error?: string
}
const pendingFilesStatus = ref<Map<string, PendingFileStatus>>(new Map())

const priorityColors: Record<TaskPriority, string> = {
  high: '#ff4d4f',
  medium: '#faad14',
  low: '#52c41a',
  none: '#d9d9d9',
}

// 优先级选项
const priorityOptions = [
  { label: '无', value: 'none' },
  { label: '低', value: 'low' },
  { label: '中', value: 'medium' },
  { label: '高', value: 'high' },
]

const renderPriorityLabel = (option: { label: string | number; value: TaskPriority }) => {
  return h('div', {
    style: {
      display: 'flex',
      alignItems: 'center',
      gap: '8px'
    }
  }, [
    h('span', {
      style: {
        width: '10px',
        height: '10px',
        borderRadius: '50%',
        display: 'inline-block',
        backgroundColor: priorityColors[option.value] || '#d9d9d9'
      }
    }),
    h('span', {
      style: {
        fontSize: '14px',
        color: '#333'
      }
    }, option.label as string)
  ])
}

// 成员选项（负责人，含"未分配"）
const assigneeOptions = computed(() => {
  const options = [{ label: '未分配', value: 0 }]
  for (const member of teamStore.currentMembers) {
    options.push({
      label: member.user.display_name,
      value: member.user_id,
    })
  }
  return options
})

// 成员选项（参与人，不含"未分配"且排除已选择的负责人）
const participantOptions = computed(() => {
  return teamStore.currentMembers
    .filter(member => member.user_id !== editForm.value.assignee_id)
    .map(member => ({
      label: member.user.display_name,
      value: member.user_id,
    }))
})

// 监听task变化，初始化表单
watch(() => props.task, (task) => {
  if (task) {
    editForm.value = {
      title: task.title,
      description: task.description || '',
      priority: task.priority,
      due_date: task.due_date ? new Date(task.due_date).getTime() : null,
      assignee_id: task.assignee_id,
      participant_ids: task.participants.map(p => p.id),
    }
    // 加载评论
    taskStore.fetchComments(task.id)
    // 同步本地未完成子任务列表（仅非拖拽状态下同步）
    if (!isDraggingItem.value) {
      localIncompleteItems.value = task.items.filter(item => !item.completed)
    }
    // 批量预加载描述中的图片
    preloadDescriptionImages(task.description)
  }
}, { immediate: true, deep: true })

// 监听评论加载完成，批量预加载附件
watch(() => taskStore.currentComments, (comments) => {
  if (comments.length > 0) {
    preloadCommentAttachments(comments)
  }
}, { deep: true })

// 当负责人改变时，从参与人列表中移除
watch(() => editForm.value.assignee_id, (newAssigneeId) => {
  if (newAssigneeId !== null && newAssigneeId !== 0) {
    editForm.value.participant_ids = editForm.value.participant_ids.filter(id => id !== newAssigneeId)
  }
})

// 关闭弹窗
function handleClose() {
  emit('update:show', false)
  emit('close')
}

// 保存更改
async function handleSave() {
  if (!props.task || !editForm.value.title.trim()) {
    message.warning('请输入任务标题')
    return
  }
  editing.value = true
  try {
    await taskStore.editTask(props.boardId, props.task.id, {
      title: editForm.value.title.trim(),
      description: stripImageTokens(editForm.value.description.trim()) || undefined,
      priority: editForm.value.priority,
      due_date: editForm.value.due_date ? new Date(editForm.value.due_date).toISOString() : undefined,
      assignee_id: editForm.value.assignee_id || undefined,
      participant_ids: editForm.value.participant_ids,
    })
    message.success('保存成功')
  } catch (error) {
    message.error(getErrorMessage(error, '保存失败'))
  } finally {
    editing.value = false
  }
}

// 删除任务
function handleDelete() {
  if (!props.task) return
  dialog.warning({
    title: '确认删除',
    content: '删除任务后无法恢复，确定要删除吗？',
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await taskStore.removeTask(props.boardId, props.task!.id)
        message.success('删除成功')
        emit('deleted')
        handleClose()
      } catch (error) {
        message.error(getErrorMessage(error, '删除失败'))
      }
    }
  })
}

// ==================== 子任务操作 ====================

async function handleAddItem() {
  if (!props.task || !newItemTitle.value.trim()) return
  addingItem.value = true
  try {
    await taskStore.addTaskItem(props.task.id, {
      title: newItemTitle.value.trim()
    })
    newItemTitle.value = ''
  } catch (error) {
    message.error(getErrorMessage(error, '添加子任务失败'))
  } finally {
    addingItem.value = false
  }
}

async function handleToggleItem(itemId: number, completed: boolean) {
  if (!props.task) return
  try {
    await taskStore.editTaskItem(props.task.id, itemId, { completed: !completed })
  } catch (error) {
    message.error(getErrorMessage(error, '更新子任务失败'))
  }
}

async function handleDeleteItem(itemId: number) {
  if (!props.task) return
  try {
    await taskStore.removeTaskItem(props.task.id, itemId)
  } catch (error) {
    message.error(getErrorMessage(error, '删除子任务失败'))
  }
}

function startEditItem(itemId: number, title: string) {
  editingItemId.value = itemId
  editingItemTitle.value = title
}

function cancelEditItem() {
  editingItemId.value = null
  editingItemTitle.value = ''
}

async function handleSaveItem(itemId: number) {
  if (!props.task || !editingItemTitle.value.trim()) {
    message.warning('子任务标题不能为空')
    return
  }
  try {
    await taskStore.editTaskItem(props.task.id, itemId, {
      title: editingItemTitle.value.trim()
    })
    cancelEditItem()
  } catch (error) {
    message.error(getErrorMessage(error, '更新子任务失败'))
  }
}

// 子任务拖拽开始
function handleItemDragStart() {
  isDraggingItem.value = true
}

// 子任务拖拽结束，调用 API 保存排序
async function handleItemDragEnd() {
  if (!props.task) return
  // 构建排序参数（基于当前 localIncompleteItems）
  const items = localIncompleteItems.value.map((item, idx) => ({
    id: item.id,
    position: idx + 1
  }))
  try {
    await taskStore.reorderTaskItemsList(props.task.id, { items })
  } catch (error) {
    message.error(getErrorMessage(error, '排序保存失败'))
    // 失败时从 props.task 恢复
    if (props.task) {
      localIncompleteItems.value = props.task.items.filter(item => !item.completed)
    }
  } finally {
    // API 完成后重置标志并主动同步 localIncompleteItems
    isDraggingItem.value = false
    if (props.task) {
      localIncompleteItems.value = props.task.items.filter(item => !item.completed)
    }
  }
}

// ==================== 评论操作 ====================

// 判断是否为图片文件
function isImageFile(file: File | UploadFileInfo): boolean {
  if ('file' in file && file.file) {
    return file.file.type.startsWith('image/')
  }
  if (file instanceof File) {
    return file.type.startsWith('image/')
  }
  return false
}

// 判断附件是否为图片
function isImageAttachment(contentType: string): boolean {
  return contentType.startsWith('image/')
}

// 获取待上传的图片文件
const pendingImages = computed(() => {
  return pendingCommentFiles.value.filter(f => f.file && isImageFile(f))
})

// 获取待上传的非图片文件
const pendingOtherFiles = computed(() => {
  return pendingCommentFiles.value.filter(f => f.file && !isImageFile(f))
})

// 移除待上传文件
function removePendingFile(fileId: string) {
  pendingCommentFiles.value = pendingCommentFiles.value.filter(file => file.id !== fileId)
  pendingFilesStatus.value.delete(fileId)
  cleanupFilePreviewUrl(fileId)
}

// 处理评论输入框粘贴事件
function handleCommentPaste(event: ClipboardEvent) {
  if (!canInteract.value) return
  const items = event.clipboardData?.items
  if (!items) return

  for (const item of items) {
    if (item.type.startsWith('image/')) {
      event.preventDefault()
      const file = item.getAsFile()
      if (file) {
        // 生成唯一ID
        const fileId = `paste-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
        const uploadFile: UploadFileInfo = {
          id: fileId,
          name: `粘贴的图片-${new Date().toLocaleTimeString()}.png`,
          status: 'pending',
          file: file,
        }
        pendingCommentFiles.value.push(uploadFile)
        pendingFilesStatus.value.set(fileId, { file: uploadFile, status: 'pending' })
      }
      return
    }
  }
}

// 是否可以发送评论（有文字或有附件）
const canSendComment = computed(() => {
  return newComment.value.trim() || pendingCommentFiles.value.length > 0
})

async function handleAddComment() {
  if (!props.task || !canSendComment.value) return
  addingComment.value = true

  // 如果没有文字但有附件，使用默认文字
  const commentContent = newComment.value.trim() || '[附件]'

  try {
    const taskId = props.task.id
    const createdComment = await taskStore.addComment(taskId, {
      content: commentContent
    })

    const filesToUpload = pendingCommentFiles.value
      .filter(item => item.file)

    if (filesToUpload.length > 0) {
      const successIds: string[] = []
      const failedIds: string[] = []

      for (const uploadFile of filesToUpload) {
        if (!uploadFile.file) continue
        const fileId = uploadFile.id
        pendingFilesStatus.value.set(fileId, { file: uploadFile, status: 'uploading' })

        try {
          await uploadCommentAttachment(createdComment.id, uploadFile.file)
          pendingFilesStatus.value.set(fileId, { file: uploadFile, status: 'success' })
          successIds.push(fileId)
        } catch (error) {
          const errorMsg = getErrorMessage(error, `上传失败`)
          pendingFilesStatus.value.set(fileId, { file: uploadFile, status: 'failed', error: errorMsg })
          failedIds.push(fileId)
          message.error(`上传附件失败: ${uploadFile.name}`)
        }
      }

      // 刷新评论列表
      await taskStore.fetchComments(taskId)

      // 只清理上传成功的文件，保留失败的文件供重试
      pendingCommentFiles.value = pendingCommentFiles.value.filter(f => failedIds.includes(f.id))
      successIds.forEach(id => {
        pendingFilesStatus.value.delete(id)
        cleanupFilePreviewUrl(id)
      })

      if (failedIds.length > 0) {
        message.warning(`${failedIds.length} 个文件上传失败，可以重试`)
      }
    }

    newComment.value = ''
  } catch (error) {
    message.error(getErrorMessage(error, '评论失败'))
  } finally {
    addingComment.value = false
  }
}

// 获取文件状态
function getFileStatus(fileId: string): PendingFileStatus | undefined {
  return pendingFilesStatus.value.get(fileId)
}

// 文件预览 URL 缓存
const filePreviewUrls = ref<Map<string, string>>(new Map())

// 创建或获取文件预览 URL（带缓存）
function getFilePreviewUrl(fileId: string, file: File): string {
  if (filePreviewUrls.value.has(fileId)) {
    return filePreviewUrls.value.get(fileId)!
  }
  const url = URL.createObjectURL(file)
  filePreviewUrls.value.set(fileId, url)
  return url
}

// 清理文件预览 URL
function cleanupFilePreviewUrl(fileId: string) {
  const url = filePreviewUrls.value.get(fileId)
  if (url) {
    URL.revokeObjectURL(url)
    filePreviewUrls.value.delete(fileId)
  }
}

// 组件卸载时清理所有预览 URL，防止内存泄漏
onBeforeUnmount(() => {
  filePreviewUrls.value.forEach((url) => {
    URL.revokeObjectURL(url)
  })
  filePreviewUrls.value.clear()
})

async function handleDeleteComment(commentId: number) {
  if (!props.task) return
  try {
    await taskStore.removeComment(props.task.id, commentId)
    message.success('删除成功')
  } catch (error) {
    message.error(getErrorMessage(error, '删除失败'))
  }
}

// 开始编辑评论
function startEditComment(comment: { id: number; content: string }) {
  editingCommentId.value = comment.id
  editingCommentContent.value = comment.content
}

// 取消编辑评论
function cancelEditComment() {
  editingCommentId.value = null
  editingCommentContent.value = ''
}

// 保存编辑的评论
async function handleSaveComment() {
  if (!props.task || !editingCommentId.value || !editingCommentContent.value.trim()) return
  try {
    await taskStore.editComment(props.task.id, editingCommentId.value, {
      content: editingCommentContent.value.trim()
    })
    message.success('评论已更新')
    cancelEditComment()
  } catch (error) {
    message.error(getErrorMessage(error, '更新评论失败'))
  }
}

// 获取头像字符
function getAvatarChar(name: string): string {
  return name?.charAt(0)?.toUpperCase() || 'U'
}

// 格式化时间
function formatTime(dateStr: string): string {
  const date = new Date(dateStr)
  return date.toLocaleString()
}

// 格式化日志时间（年月日时分秒）
function formatLogTime(dateStr: string): string {
  const date = new Date(dateStr)
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  const seconds = String(date.getSeconds()).padStart(2, '0')
  return `${year}-${month}-${day} ${hours}:${minutes}:${seconds}`
}

// 上传图片函数（用于富文本编辑器）
async function handleUploadImage(file: File): Promise<string> {
  if (!props.task) {
    throw new Error('任务不存在')
  }
  const response = await uploadTaskImage(props.task.id, file)
  // 返回签名URL用于编辑器即时预览；保存时会剥离token，避免将时效token持久化到描述中
  return response.data.data.url || await resourceStore.getImageUrl(response.data.data.id)
}

// 从描述 HTML 中提取图片 ID
function extractImageIdsFromHtml(html: string | null): number[] {
  if (!html) return []
  const ids: number[] = []
  // 匹配 /api/task-images/{id} 格式的 URL
  const regex = /\/api\/task-images\/(\d+)/g
  let match
  while ((match = regex.exec(html)) !== null) {
    const idStr = match[1]
    if (idStr) {
      const id = parseInt(idStr, 10)
      if (!isNaN(id) && !ids.includes(id)) {
        ids.push(id)
      }
    }
  }
  return ids
}

// 批量预加载描述中的图片
function preloadDescriptionImages(description: string | null) {
  const imageIds = extractImageIdsFromHtml(description)
  if (imageIds.length > 0) {
    resourceStore.preloadImages(imageIds)
  }
}

// 批量预加载评论附件
function preloadCommentAttachments(comments: Array<{ attachments?: Array<{ id: number }> }>) {
  const attachmentIds: number[] = []
  for (const comment of comments) {
    if (comment.attachments) {
      for (const att of comment.attachments) {
        if (!attachmentIds.includes(att.id)) {
          attachmentIds.push(att.id)
        }
      }
    }
  }
  if (attachmentIds.length > 0) {
    resourceStore.preloadAttachments(attachmentIds)
  }
}
</script>

<template>
  <n-drawer
    :show="show"
    :width="760"
    placement="right"
    @update:show="$emit('update:show', $event)"
  >
    <n-drawer-content v-if="task" closable>
      <template #header>
        <div class="drawer-header">
          <span class="header-title">任务详情</span>
        </div>
      </template>

      <div class="task-detail">
        <!-- 基本信息 -->
        <div class="section">
          <n-form-item label="标题">
            <n-input
              v-model:value="editForm.title"
              placeholder="输入任务标题"
              maxlength="200"
              :disabled="!canManageTask"
            />
          </n-form-item>

          <n-form-item label="描述">
            <RichTextEditor
              v-model="editForm.description"
              placeholder="输入任务描述..."
              :disabled="!canManageTask"
              :task-id="task?.id"
              :upload-image-fn="handleUploadImage"
            />
          </n-form-item>
        </div>

        <!-- 属性 -->
        <div class="section">
          <div class="props-grid">
            <n-form-item label="优先级">
              <n-select
                v-model:value="editForm.priority"
                :options="priorityOptions"
                :render-label="renderPriorityLabel"
                placeholder="选择优先级"
                :disabled="!canManageTask"
              />
            </n-form-item>

            <n-form-item label="截止日期">
              <n-date-picker
                v-model:value="editForm.due_date"
                type="datetime"
                clearable
                placeholder="选择截止日期"
                style="width: 100%"
                :disabled="!canManageTask"
              />
            </n-form-item>

            <n-form-item label="负责人">
              <n-select
                v-model:value="editForm.assignee_id"
                :options="assigneeOptions"
                placeholder="选择负责人"
                clearable
                :disabled="!canManageTask"
              />
            </n-form-item>

            <n-form-item label="参与人">
              <n-select
                v-model:value="editForm.participant_ids"
                :options="participantOptions"
                multiple
                placeholder="选择参与人"
                :disabled="!canManageTask"
              />
            </n-form-item>
          </div>
        </div>

        <!-- 操作按钮 -->
        <div class="section actions">
          <n-space>
            <n-tooltip :disabled="canManageTask">
              <template #trigger>
                <n-button type="primary" :loading="editing" :disabled="!canManageTask" @click="handleSave">
                  保存更改
                </n-button>
              </template>
              需要任务管理权限
            </n-tooltip>
            <n-tooltip :disabled="canManageTask">
              <template #trigger>
                <n-button type="error" ghost :disabled="!canManageTask" @click="handleDelete">
                  删除任务
                </n-button>
              </template>
              需要任务管理权限
            </n-tooltip>
          </n-space>
        </div>

        <!-- 子任务 -->
        <div class="section">
          <div class="section-title">
            子任务
            <span v-if="task.items.length > 0" class="item-count">
              ({{ task.items.filter(i => i.completed).length }}/{{ task.items.length }})
            </span>
          </div>

          <!-- 子任务列表 -->
          <div class="items-list">
            <!-- 未完成的子任务（可拖拽排序） -->
            <draggable
              v-model="localIncompleteItems"
              item-key="id"
              handle=".item-drag-handle"
              :disabled="!canInteract"
              ghost-class="item-row-ghost"
              @start="handleItemDragStart"
              @end="handleItemDragEnd"
            >
              <template #item="{ element: item }">
                <div class="item-row">
                  <!-- 拖拽手柄 -->
                  <span v-if="canInteract" class="item-drag-handle" title="拖拽排序">⋮⋮</span>
                  <n-checkbox
                    :checked="item.completed"
                    :disabled="editingItemId === item.id || !canInteract"
                    @update:checked="canInteract && handleToggleItem(item.id, item.completed)"
                  />
                  <!-- 编辑模式 -->
                  <template v-if="editingItemId === item.id">
                    <n-input
                      v-model:value="editingItemTitle"
                      size="small"
                      class="item-edit-input"
                      @keydown.enter="handleSaveItem(item.id)"
                      @keydown.escape="cancelEditItem"
                    />
                    <n-button text type="primary" size="tiny" @click="handleSaveItem(item.id)">
                      保存
                    </n-button>
                    <n-button text size="tiny" @click="cancelEditItem">
                      取消
                    </n-button>
                  </template>
                  <!-- 显示模式 -->
                  <template v-else>
                    <span
                      class="item-title"
                      :class="{ editable: canManageItem(item) }"
                      @click="canManageItem(item) && startEditItem(item.id, item.title)"
                    >
                      {{ item.title }}
                    </span>
                    <n-button
                      text
                      type="info"
                      size="tiny"
                      :disabled="!canManageItem(item)"
                      @click="startEditItem(item.id, item.title)"
                    >
                      编辑
                    </n-button>
                    <n-button
                      text
                      type="error"
                      size="tiny"
                      :disabled="!canManageItem(item)"
                      @click="handleDeleteItem(item.id)"
                    >
                      删除
                    </n-button>
                  </template>
                </div>
              </template>
            </draggable>
            <!-- 已完成的子任务（固定在末尾，不可拖拽） -->
            <div
              v-for="item in completedItems"
              :key="item.id"
              class="item-row item-completed"
            >
              <n-checkbox
                :checked="item.completed"
                :disabled="!canInteract"
                @update:checked="canInteract && handleToggleItem(item.id, item.completed)"
              />
              <span class="item-title completed">
                {{ item.title }}
              </span>
              <n-button
                text
                type="error"
                size="tiny"
                :disabled="!canManageItem(item)"
                @click="handleDeleteItem(item.id)"
              >
                删除
              </n-button>
            </div>
          </div>

          <!-- 添加子任务 -->
          <div class="add-item">
            <n-input
              v-model:value="newItemTitle"
              placeholder="添加子任务..."
              size="small"
              :disabled="!canInteract"
              @keydown.enter="canInteract && handleAddItem()"
            />
            <n-button
              type="primary"
              size="small"
              :loading="addingItem"
              :disabled="!canInteract || !newItemTitle.trim()"
              @click="handleAddItem"
            >
              添加
            </n-button>
          </div>
        </div>

        <!-- 操作日志 -->
        <div class="section logs-section">
          <div class="section-title">操作记录 ({{ task.logs?.length || 0 }})</div>
          <div class="logs-list">
            <div
              v-for="log in task.logs || []"
              :key="log.id"
              class="log-item"
            >
              <span class="log-time">{{ formatLogTime(log.created_at) }}</span>
              <span class="log-content">{{ log.content }}</span>
              <span v-if="log.user" class="log-user">- {{ log.user.display_name }}</span>
            </div>
            <n-empty
              v-if="!task.logs || task.logs.length === 0"
              description="暂无操作记录"
              size="small"
            />
          </div>
        </div>

        <!-- 评论 -->
        <div class="section comments-section">
          <div class="section-title">评论 ({{ taskStore.currentComments.length }})</div>

          <!-- 评论列表 -->
          <div class="comments-list">
            <n-spin :show="taskStore.commentsLoading">
              <div
                v-for="comment in taskStore.currentComments"
                :key="comment.id"
                class="comment-item"
                :class="{ 'comment-item-editing': editingCommentId === comment.id }"
              >
                <n-avatar :size="32" round>
                  {{ getAvatarChar(comment.user.display_name) }}
                </n-avatar>
                <div class="comment-content">
                  <div class="comment-header">
                    <span class="comment-author">{{ comment.user.display_name }}</span>
                    <span class="comment-time">{{ formatTime(comment.created_at) }}</span>
                  </div>
                  <!-- 编辑模式 -->
                  <template v-if="editingCommentId === comment.id">
                    <n-input
                      v-model:value="editingCommentContent"
                      type="textarea"
                      :rows="2"
                      size="small"
                    />
                    <AttachmentUpload
                      :comment-id="comment.id"
                      v-model:attachments="comment.attachments"
                      :disabled="!canInteract"
                      @refresh="taskStore.fetchComments(task.id)"
                      v-if="comment.attachments"
                    />
                    <div class="comment-edit-actions">
                      <n-button type="primary" size="tiny" @click="handleSaveComment">保存</n-button>
                      <n-button size="tiny" @click="cancelEditComment">取消</n-button>
                    </div>
                  </template>
                  <!-- 显示模式 -->
                  <template v-else>
                    <div class="comment-text">{{ comment.content }}</div>
                    <!-- 图片附件展示（可点击放大） -->
                    <div
                      v-if="comment.attachments?.some(a => isImageAttachment(a.content_type))"
                      class="comment-images"
                    >
                      <n-image-group>
                        <ImageWithSkeleton
                          v-for="attachment in (comment.attachments ?? []).filter(a => isImageAttachment(a.content_type))"
                          :key="attachment.id"
                          :src="resourceStore.getCachedAttachmentUrl(attachment.id)"
                          :alt="attachment.filename"
                          :width="120"
                          :height="90"
                          object-fit="cover"
                          :preview-src="resourceStore.getCachedAttachmentUrl(attachment.id)"
                          class="comment-image-item"
                        />
                      </n-image-group>
                    </div>
                    <!-- 非图片附件展示 -->
                    <div
                      v-if="comment.attachments?.some(a => !isImageAttachment(a.content_type))"
                      class="comment-files"
                    >
                      <a
                        v-for="attachment in (comment.attachments ?? []).filter(a => !isImageAttachment(a.content_type))"
                        :key="attachment.id"
                        :href="resourceStore.getCachedAttachmentUrl(attachment.id)"
                        :download="attachment.filename"
                        class="attachment-file"
                      >
                        <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor" style="margin-right: 4px; vertical-align: middle;">
                          <path d="M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z"/>
                        </svg>
                        {{ attachment.filename }}
                      </a>
                    </div>
                    <div class="comment-actions">
                      <n-button
                        v-if="comment.user_id === userStore.userInfo?.id || permissionStore.isAdmin"
                        text
                        type="primary"
                        size="tiny"
                        @click="startEditComment(comment)"
                      >
                        编辑
                      </n-button>
                      <n-button
                        v-if="comment.user_id === userStore.userInfo?.id || permissionStore.isAdmin"
                        text
                        type="error"
                        size="tiny"
                        @click="handleDeleteComment(comment.id)"
                      >
                        删除
                      </n-button>
                    </div>
                  </template>
                </div>
              </div>
              <n-empty
                v-if="!taskStore.commentsLoading && taskStore.currentComments.length === 0"
                description="暂无评论"
                size="small"
              />
            </n-spin>
          </div>

          <!-- 添加评论 -->
          <div class="add-comment" @paste="handleCommentPaste">
            <n-input
              v-model:value="newComment"
              type="textarea"
              placeholder="输入评论...（可直接粘贴图片）"
              :rows="2"
              :disabled="!canInteract"
            />
            <!-- 待上传图片预览 -->
            <div v-if="pendingImages.length > 0" class="pending-images">
              <n-image-group>
                <div
                  v-for="file in pendingImages"
                  :key="file.id"
                  class="pending-image-item"
                  :class="{ 'upload-failed': getFileStatus(file.id)?.status === 'failed' }"
                >
                  <n-image
                    v-if="file.file"
                    :src="getFilePreviewUrl(file.id, file.file)"
                    :alt="file.name"
                    width="80"
                    height="80"
                    object-fit="cover"
                    :preview-src="getFilePreviewUrl(file.id, file.file)"
                    class="pending-image-preview"
                  />
                  <div class="pending-image-overlay">
                    <span v-if="getFileStatus(file.id)?.status === 'failed'" class="upload-error-icon">⚠️</span>
                    <n-button
                      text
                      size="tiny"
                      class="remove-btn"
                      @click.stop="removePendingFile(file.id)"
                    >
                      ✕
                    </n-button>
                  </div>
                </div>
              </n-image-group>
            </div>
            <!-- 待上传文件列表 -->
            <div v-if="pendingOtherFiles.length > 0" class="pending-files">
              <div
                v-for="file in pendingOtherFiles"
                :key="file.id"
                class="pending-file-item"
                :class="{ 'upload-failed': getFileStatus(file.id)?.status === 'failed' }"
              >
                <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor" class="file-icon">
                  <path d="M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z"/>
                </svg>
                <span class="pending-file-name">{{ file.name }}</span>
                <span v-if="getFileStatus(file.id)?.status === 'failed'" class="upload-error-badge">失败</span>
                <n-button
                  v-if="canInteract"
                  text
                  type="error"
                  size="tiny"
                  @click="removePendingFile(file.id)"
                >
                  移除
                </n-button>
              </div>
            </div>
            <div class="add-comment-actions">
              <n-upload
                v-model:file-list="pendingCommentFiles"
                :show-file-list="false"
                :default-upload="false"
                accept="image/*,.pdf,.doc,.docx,.xls,.xlsx,.zip,.rar,.txt"
                :disabled="!canInteract || addingComment"
                multiple
              >
                <n-button size="small" :disabled="!canInteract || addingComment">
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor" style="margin-right: 4px;">
                    <path d="M16.5 6v11.5c0 2.21-1.79 4-4 4s-4-1.79-4-4V5c0-1.38 1.12-2.5 2.5-2.5s2.5 1.12 2.5 2.5v10.5c0 .55-.45 1-1 1s-1-.45-1-1V6H10v9.5c0 1.38 1.12 2.5 2.5 2.5s2.5-1.12 2.5-2.5V5c0-2.21-1.79-4-4-4S7 2.79 7 5v12.5c0 3.04 2.46 5.5 5.5 5.5s5.5-2.46 5.5-5.5V6h-1.5z"/>
                  </svg>
                  选择附件
                </n-button>
              </n-upload>
              <n-button
                type="primary"
                size="small"
                :loading="addingComment"
                :disabled="!canInteract || addingComment || !canSendComment"
                @click="handleAddComment"
              >
                发送
              </n-button>
            </div>
          </div>
        </div>

        <!-- 元信息 -->
        <div class="section meta-info">
          <div class="meta-item">
            <span class="meta-label">创建者:</span>
            <span>{{ task.creator.display_name }}</span>
          </div>
          <div class="meta-item">
            <span class="meta-label">创建时间:</span>
            <span>{{ formatTime(task.created_at) }}</span>
          </div>
          <div class="meta-item">
            <span class="meta-label">更新时间:</span>
            <span>{{ formatTime(task.updated_at) }}</span>
          </div>
        </div>
      </div>
    </n-drawer-content>
  </n-drawer>
</template>

<style scoped>
.drawer-header {
  display: flex;
  align-items: center;
}

.header-title {
  font-size: 16px;
  font-weight: 600;
}

.task-detail {
  padding: 0 4px;
}

.section {
  margin-bottom: 24px;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #333;
  margin-bottom: 12px;
}

.item-count {
  font-weight: 400;
  color: #666;
}

.props-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.actions {
  padding: 16px 0;
  border-top: 1px solid #f0f0f0;
  border-bottom: 1px solid #f0f0f0;
}

/* 子任务样式 */
.items-list {
  margin-bottom: 12px;
}

.items-list :deep(.n-checkbox-box) {
  border-radius: 999px;
}

.item-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 0;
  border-bottom: 1px solid #f5f5f5;
}

.item-row-ghost {
  opacity: 0.5;
  background: #e8f5e9;
}

.item-drag-handle {
  cursor: grab;
  color: #999;
  font-size: 12px;
  user-select: none;
  padding: 0 4px;
}

.item-drag-handle:hover {
  color: #18a058;
}

.item-drag-handle:active {
  cursor: grabbing;
}

.item-title {
  flex: 1;
  min-width: 0;
  font-size: 14px;
  color: #333;
  word-break: break-word;
}

.item-title.completed {
  text-decoration: line-through;
  color: #999;
}

.item-title.editable {
  cursor: pointer;
}

.item-title.editable:hover {
  color: #18a058;
}

.item-edit-input {
  flex: 1;
}

.add-item {
  display: flex;
  gap: 8px;
}

.add-item .n-input {
  flex: 1;
}

/* 操作日志样式 */
.logs-section {
  padding-top: 8px;
}

.logs-list {
  max-height: 200px;
  overflow-y: auto;
}

.log-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 0;
  border-bottom: 1px solid #f5f5f5;
  font-size: 13px;
}

.log-time {
  color: #999;
  font-size: 12px;
  flex-shrink: 0;
}

.log-content {
  color: #666;
  word-break: break-word;
  flex: 1;
  min-width: 0;
}

.log-user {
  color: #999;
  font-size: 12px;
}

/* 评论样式 */
.comments-section {
  padding-top: 8px;
}

.comments-list {
  max-height: 400px;
  overflow-y: auto;
  margin-bottom: 16px;
}

.comment-item {
  display: flex;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid #f5f5f5;
}

.comment-item-editing {
  flex-direction: column;
  background: #fafafa;
  padding: 12px;
  border-radius: 8px;
  margin: 8px 0;
}

.comment-item-editing .comment-content {
  width: 100%;
  max-height: none;
}

.comment-content {
  flex: 1;
}

.comment-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.comment-author {
  font-size: 13px;
  font-weight: 500;
  color: #333;
}

.comment-time {
  font-size: 12px;
  color: #999;
}

.comment-text {
  font-size: 14px;
  color: #666;
  line-height: 1.5;
  white-space: pre-wrap;
}

.comment-actions {
  display: flex;
  gap: 8px;
  margin-top: 4px;
}

.comment-edit-actions {
  display: flex;
  gap: 8px;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid #e8e8e8;
}

.add-comment {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.add-comment-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

/* 待上传图片预览 */
.pending-images {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.pending-image-item {
  position: relative;
  width: 80px;
  height: 80px;
  border-radius: 4px;
  overflow: hidden;
  border: 2px solid #e0e0e0;
}

.pending-image-item.upload-failed {
  border-color: #ff4d4f;
}

.pending-image-preview {
  width: 80px;
  height: 80px;
  border-radius: 4px;
  cursor: pointer;
}

.pending-image-preview :deep(img) {
  border-radius: 4px;
}

.pending-image-overlay {
  position: absolute;
  top: 0;
  right: 0;
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 2px;
  background: rgba(0, 0, 0, 0.5);
  border-radius: 0 0 0 4px;
}

.pending-image-overlay .remove-btn {
  color: #fff;
  font-size: 12px;
}

.upload-error-icon {
  font-size: 12px;
}

/* 待上传文件列表 */
.pending-files {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.pending-file-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px;
  background: #f5f5f5;
  border-radius: 4px;
  font-size: 12px;
  flex: 0 0 auto;
}

.pending-file-item.upload-failed {
  background: #fff2f0;
  border: 1px solid #ffccc7;
}

.file-icon {
  flex-shrink: 0;
}

.pending-file-name {
  flex: 1;
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.upload-error-badge {
  color: #ff4d4f;
  font-size: 11px;
  padding: 1px 4px;
  background: #fff2f0;
  border-radius: 2px;
}

/* 元信息 */
.meta-info {
  padding-top: 16px;
  border-top: 1px solid #f0f0f0;
}

.meta-item {
  display: flex;
  gap: 8px;
  font-size: 13px;
  color: #666;
  margin-bottom: 8px;
}

.meta-label {
  color: #999;
}

/* 评论图片附件样式 */
.comment-images {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.comment-image-item {
  border-radius: 4px;
  cursor: pointer;
  transition: opacity 0.2s;
}

.comment-image-item:hover {
  opacity: 0.85;
}

/* 评论文件附件样式 */
.comment-files {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.attachment-file {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 10px;
  background: #f5f5f5;
  border-radius: 4px;
  font-size: 12px;
  color: #18a058;
  text-decoration: none;
  transition: background 0.2s;
}

.attachment-file:hover {
  background: #e8f5e9;
}

</style>
