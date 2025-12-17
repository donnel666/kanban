<script setup lang="ts">
import { ref, watch, computed, onMounted, onBeforeUnmount, onActivated, onDeactivated, nextTick } from 'vue'
import { useEditor, EditorContent } from '@tiptap/vue-3'
import StarterKit from '@tiptap/starter-kit'
import ImageWithLoadingExtension from './editor/ImageExtension'
import Link from '@tiptap/extension-link'
import Placeholder from '@tiptap/extension-placeholder'
import TextAlign from '@tiptap/extension-text-align'
import Underline from '@tiptap/extension-underline'
import TextStyle from '@tiptap/extension-text-style'
import { Color } from '@tiptap/extension-color'
import Highlight from '@tiptap/extension-highlight'
import CodeBlockLowlight from '@tiptap/extension-code-block-lowlight'
import Table from '@tiptap/extension-table'
import TableRow from '@tiptap/extension-table-row'
import TableCell from '@tiptap/extension-table-cell'
import TableHeader from '@tiptap/extension-table-header'
import TaskList from '@tiptap/extension-task-list'
import TaskItem from '@tiptap/extension-task-item'
import CharacterCount from '@tiptap/extension-character-count'
import { common, createLowlight } from 'lowlight'
import { useMessage, NImage } from 'naive-ui'
import { useResourceStore } from '@/stores/resource'

const resourceStore = useResourceStore()
import { compressImage } from '@/utils/imageCompressor'
import RichTextEditorToolbar from './RichTextEditorToolbar.vue'

const lowlight = createLowlight(common)
const message = useMessage()

const props = defineProps<{
  modelValue: string
  placeholder?: string
  disabled?: boolean
  taskId?: number
  uploadImageFn?: (file: File) => Promise<string>
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

// 全屏模式状态
const isFullscreen = ref(false)
// 扩展模式（覆盖弹窗）
const isExpanded = ref(false)

// 颜色状态
const currentTextColor = ref('#000000')
const currentHighlightColor = ref('#ffffff')

// 图片预览状态
const previewImageSrc = ref('')
const previewImageRef = ref<InstanceType<typeof NImage> | null>(null)

// 创建编辑器
const editor = useEditor({
  content: props.modelValue || '',
  editable: !props.disabled,
  extensions: [
    StarterKit.configure({
      heading: { levels: [1, 2, 3, 4, 5, 6] },
      codeBlock: false, // 使用CodeBlockLowlight替代
    }),
    ImageWithLoadingExtension.configure({
      inline: true,
    }),
    Link.configure({
      openOnClick: false,
      HTMLAttributes: {
        target: '_blank',
        rel: 'noopener noreferrer',
      },
    }),
    Placeholder.configure({
      placeholder: props.placeholder || '输入内容...',
    }),
    TextAlign.configure({
      types: ['heading', 'paragraph'],
    }),
    Underline,
    TextStyle,
    Color,
    Highlight.configure({
      multicolor: true,
    }),
    CodeBlockLowlight.configure({
      lowlight,
    }),
    Table.configure({
      resizable: true,
    }),
    TableRow,
    TableCell,
    TableHeader,
    TaskList,
    TaskItem.configure({
      nested: true,
    }),
    CharacterCount,
  ],
  onUpdate: ({ editor }) => {
    emit('update:modelValue', editor.getHTML())
  },
  onSelectionUpdate: ({ editor }) => {
    const highlightColor = editor.getAttributes('highlight').color
    currentHighlightColor.value = highlightColor || '#ffffff'
  },
})

// 监听外部值变化
watch(() => props.modelValue, (newVal) => {
  if (editor.value && editor.value.getHTML() !== newVal) {
    editor.value.commands.setContent(newVal || '')
  }
})

// 监听 disabled 变化
watch(() => props.disabled, (newVal) => {
  if (editor.value) {
    editor.value.setEditable(!newVal)
  }
})

// 字数统计
const characterCount = computed(() => {
  return editor.value?.storage.characterCount.characters() || 0
})

const wordCount = computed(() => {
  return editor.value?.storage.characterCount.words() || 0
})

// 上传图片
async function uploadImage(file: File): Promise<string | null> {
  if (props.uploadImageFn) {
    try {
      return await props.uploadImageFn(file)
    } catch (error) {
      message.error('图片上传失败')
      return null
    }
  }
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as string)
    reader.onerror = () => {
      message.error('图片读取失败')
      resolve(null)
    }
    reader.readAsDataURL(file)
  })
}

// 插入图片
async function insertImage(file: File) {
  // 先压缩图片（无损，只缩小尺寸）
  const compressedFile = await compressImage(file, {
    maxWidth: 1920,
    maxHeight: 1080,
  })
  const url = await uploadImage(compressedFile)
  if (url && editor.value) {
    editor.value.chain().focus().setImage({ src: url }).run()
  } else if (!url) {
    message.error('图片插入失败')
  }
}

// 处理图片粘贴
function handlePaste(event: ClipboardEvent) {
  if (!editor.value || props.disabled) return
  const items = event.clipboardData?.items
  if (!items) return
  for (const item of items) {
    if (item.type.startsWith('image/')) {
      event.preventDefault()
      const file = item.getAsFile()
      if (file) insertImage(file)
      return
    }
  }
}

// 处理图片拖拽
function handleDrop(event: DragEvent) {
  if (!editor.value || props.disabled) return
  const files = event.dataTransfer?.files
  if (!files || files.length === 0) return
  for (const file of files) {
    if (file.type.startsWith('image/')) {
      event.preventDefault()
      insertImage(file)
      return
    }
  }
}


// 切换全屏模式
function toggleFullscreen() {
  isFullscreen.value = !isFullscreen.value
  // 进入全屏时关闭扩展模式
  if (isFullscreen.value) {
    isExpanded.value = false
  }
  document.body.style.overflow = isFullscreen.value ? 'hidden' : ''
}

// 切换扩展模式（覆盖弹窗）
function toggleExpanded() {
  isExpanded.value = !isExpanded.value
  // 进入扩展模式时关闭全屏模式
  if (isExpanded.value) {
    isFullscreen.value = false
    document.body.style.overflow = ''
  }
}

// ESC 退出全屏或扩展模式
function handleKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    if (isFullscreen.value) {
      event.preventDefault()
      event.stopPropagation()
      toggleFullscreen()
    } else if (isExpanded.value) {
      event.preventDefault()
      event.stopPropagation()
      toggleExpanded()
    }
  }
}

// 添加事件监听器
function addEventListeners() {
  // 使用捕获阶段处理，确保在 NModal 之前拦截 ESC 键
  document.addEventListener('keydown', handleKeydown, true)
}

// 移除事件监听器
function removeEventListeners() {
  document.removeEventListener('keydown', handleKeydown, true)
  if (isFullscreen.value) document.body.style.overflow = ''
}

// 组件挂载时添加事件监听器
onMounted(() => {
  addEventListeners()
})

// keep-alive 激活时重新添加事件监听器
onActivated(() => {
  addEventListeners()
})

// keep-alive 停用时移除事件监听器（防止内存泄漏）
onDeactivated(() => {
  removeEventListeners()
})

// 组件卸载时清理
onBeforeUnmount(() => {
  removeEventListeners()
  // 销毁编辑器实例，防止内存泄漏
  editor.value?.destroy()
})

// 处理工具栏图片上传
function handleToolbarUpload(file: File) {
  insertImage(file)
}

// 从图片URL中提取图片ID
function extractImageId(src: string): number | null {
  const match = src.match(/\/api\/task-images\/(\d+)/)
  return match?.[1] ? parseInt(match[1], 10) : null
}

// 处理编辑器内图片点击
async function handleEditorClick(event: MouseEvent) {
  const target = event.target as HTMLElement
  if (target.tagName === 'IMG') {
    const imgSrc = (target as HTMLImageElement).src
    const imageId = extractImageId(imgSrc)

    // 如果是任务图片，获取最新的签名URL
    if (imageId) {
      try {
        previewImageSrc.value = await resourceStore.getImageUrl(imageId)
      } catch (error) {
        console.error('获取图片URL失败:', error)
        previewImageSrc.value = imgSrc
      }
    } else {
      previewImageSrc.value = imgSrc
    }

    // 触发 NImage 的预览功能（显式调用 showPreview 更可靠）
    nextTick(() => {
      const imageInstance = previewImageRef.value as { showPreview?: () => void } | null
      imageInstance?.showPreview?.()
    })
  }
}
</script>

<template>
  <div
    class="rich-text-editor"
    :class="{ fullscreen: isFullscreen, expanded: isExpanded, disabled: disabled }"
    @paste="handlePaste"
    @drop.prevent="handleDrop"
    @dragover.prevent
  >
    <!-- 工具栏 -->
    <RichTextEditorToolbar
      v-if="!disabled"
      :editor="editor"
      :is-fullscreen="isFullscreen"
      :is-expanded="isExpanded"
      :current-text-color="currentTextColor"
      :current-highlight-color="currentHighlightColor"
      @update:current-text-color="currentTextColor = $event"
      @update:current-highlight-color="currentHighlightColor = $event"
      @toggle-fullscreen="toggleFullscreen"
      @toggle-expanded="toggleExpanded"
      @upload-image="handleToolbarUpload"
    />

    <!-- 编辑器内容区 -->
    <div class="editor-wrapper" @click="handleEditorClick">
      <editor-content :editor="editor" class="editor-content" />
    </div>

    <!-- 图片预览（使用 NImage 内置预览功能，仅在有预览图片时渲染） -->
    <n-image
      v-if="previewImageSrc"
      ref="previewImageRef"
      :src="previewImageSrc"
      :preview-src="previewImageSrc"
      style="display: none;"
    />

    <!-- 底部状态栏 -->
    <div class="status-bar" v-if="!disabled">
      <span>字符: {{ characterCount }}</span>
      <span style="margin-left: 16px">词数: {{ wordCount }}</span>
    </div>

    <!-- 全屏模式下的提示 -->
    <div v-if="isFullscreen" class="fullscreen-hint">按 ESC 退出全屏</div>
  </div>
</template>

<style scoped>
.rich-text-editor {
  border: 1px solid #e0e0e0;
  border-radius: 6px;
  background: #fff;
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 100%;
  overflow: hidden;
}

.rich-text-editor.disabled {
  background: #f5f5f5;
  pointer-events: none;
}

.rich-text-editor.fullscreen {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 9999;
  border-radius: 0;
  border: none;
}

.rich-text-editor.expanded {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  width: min(770px, 100vw);
  z-index: 1000;
  border-radius: 0;
  border: none;
  box-shadow: -2px 0 8px rgba(0, 0, 0, 0.15);
}

.editor-wrapper {
  flex: 1;
  overflow-y: auto;
  min-height: 200px;
}

.rich-text-editor.fullscreen .editor-wrapper,
.rich-text-editor.expanded .editor-wrapper {
  min-height: auto;
  flex: 1;
}

.editor-content {
  height: 100%;
}

.editor-content :deep(.tiptap) {
  padding: 12px 16px;
  min-height: 180px;
  outline: none;
  overflow-wrap: break-word;
  word-wrap: break-word;
}

.rich-text-editor.fullscreen .editor-content :deep(.tiptap) {
  min-height: calc(100vh - 160px);
}

.rich-text-editor.expanded .editor-content :deep(.tiptap) {
  min-height: 100%;
  height: 100%;
}

.editor-content :deep(.tiptap p.is-editor-empty:first-child::before) {
  color: #adb5bd;
  content: attr(data-placeholder);
  float: left;
  height: 0;
  pointer-events: none;
}

.editor-content :deep(.tiptap h1) { font-size: 1.75em; font-weight: 700; margin: 0.75em 0 0.5em; }
.editor-content :deep(.tiptap h2) { font-size: 1.5em; font-weight: 600; margin: 0.75em 0 0.5em; }
.editor-content :deep(.tiptap h3) { font-size: 1.25em; font-weight: 600; margin: 0.75em 0 0.5em; }
.editor-content :deep(.tiptap h4) { font-size: 1.1em; font-weight: 600; margin: 0.75em 0 0.5em; }
.editor-content :deep(.tiptap h5) { font-size: 1em; font-weight: 600; margin: 0.75em 0 0.5em; }
.editor-content :deep(.tiptap h6) { font-size: 0.9em; font-weight: 600; margin: 0.75em 0 0.5em; }
.editor-content :deep(.tiptap p) { margin: 0.5em 0; line-height: 1.6; }
.editor-content :deep(.tiptap ul), .editor-content :deep(.tiptap ol) { padding-left: 1.5em; margin: 0.5em 0; }
.editor-content :deep(.tiptap li) { margin: 0.25em 0; }
.editor-content :deep(.tiptap a) { color: #18a058; text-decoration: underline; word-break: break-all; }

/* 自定义图片组件样式 */
.editor-content :deep(.tiptap .image-wrapper) {
  display: inline-block;
  max-width: 100%;
}

.editor-content :deep(.tiptap .image-wrapper img.image-loaded) {
  max-width: 100%;
  height: auto;
  border-radius: 4px;
  margin: 0.5em 0;
  display: block;
  cursor: zoom-in;
  transition: opacity 0.2s;
}

.editor-content :deep(.tiptap .image-wrapper img.image-loaded:hover) {
  opacity: 0.9;
}

/* 引用块 */
.editor-content :deep(.tiptap blockquote) {
  border-left: 4px solid #18a058;
  margin: 1em 0;
  padding: 0.5em 1em;
  background: #f9f9f9;
  color: #666;
}

/* 代码块 */
.editor-content :deep(.tiptap pre) {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 1em;
  border-radius: 6px;
  overflow-x: auto;
  margin: 1em 0;
  font-family: 'Fira Code', 'Consolas', monospace;
  font-size: 14px;
  max-width: 100%;
  white-space: pre-wrap;
  word-wrap: break-word;
}

.editor-content :deep(.tiptap pre code) {
  background: none;
  padding: 0;
  color: inherit;
}

/* 行内代码 */
.editor-content :deep(.tiptap code) {
  background: #f0f0f0;
  padding: 0.2em 0.4em;
  border-radius: 3px;
  font-family: 'Fira Code', 'Consolas', monospace;
  font-size: 0.9em;
  color: #e83e8c;
}

/* 表格 */
.editor-content :deep(.tiptap table) {
  border-collapse: collapse;
  margin: 1em 0;
  width: 100%;
  table-layout: fixed;
  overflow-wrap: break-word;
}

.editor-content :deep(.tiptap th),
.editor-content :deep(.tiptap td) {
  border: 1px solid #d0d0d0;
  padding: 8px 12px;
  text-align: left;
  min-width: 80px;
}

.editor-content :deep(.tiptap th) {
  background: #f5f5f5;
  font-weight: 600;
}

.editor-content :deep(.tiptap .selectedCell) {
  background: #e8f5e9;
}

/* 任务列表 */
.editor-content :deep(.tiptap ul[data-type="taskList"]) {
  list-style: none;
  padding-left: 0;
}

.editor-content :deep(.tiptap ul[data-type="taskList"] li) {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}

.editor-content :deep(.tiptap ul[data-type="taskList"] li > label) {
  flex-shrink: 0;
  margin-top: 4px;
}

.editor-content :deep(.tiptap ul[data-type="taskList"] li > div) {
  flex: 1;
}

.editor-content :deep(.tiptap ul[data-type="taskList"] input[type="checkbox"]) {
  width: 16px;
  height: 16px;
  cursor: pointer;
}

/* 分割线 */
.editor-content :deep(.tiptap hr) {
  border: none;
  border-top: 2px solid #e0e0e0;
  margin: 1.5em 0;
}

/* 状态栏 */
.status-bar {
  padding: 4px 12px;
  font-size: 12px;
  color: #999;
  background: #fafafa;
  border-top: 1px solid #e0e0e0;
}

.fullscreen-hint {
  position: absolute;
  bottom: 40px;
  right: 16px;
  padding: 8px 16px;
  background: rgba(0, 0, 0, 0.6);
  color: #fff;
  border-radius: 4px;
  font-size: 13px;
}
</style>

<!-- 全局样式：颜色选择器面板（因为是teleport到body的） -->
<style>
.n-color-picker-panel .n-color-picker-swatches {
  display: flex !important;
  flex-wrap: nowrap !important;
  gap: 4px !important;
}
</style>
