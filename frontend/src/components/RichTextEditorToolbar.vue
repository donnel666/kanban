<script setup lang="ts">
import { computed } from 'vue'
import type { Editor } from '@tiptap/vue-3'
import {
  NButton,
  NButtonGroup,
  NSpace,
  NUpload,
  NTooltip,
  NDivider,
  NColorPicker,
  NDropdown,
  type UploadFileInfo
} from 'naive-ui'

const props = defineProps<{
  editor: Editor | undefined
  isFullscreen: boolean
  isExpanded: boolean
  currentTextColor: string
  currentHighlightColor: string
}>()

const emit = defineEmits<{
  'update:currentTextColor': [value: string]
  'update:currentHighlightColor': [value: string]
  'toggle-fullscreen': []
  'toggle-expanded': []
  'upload-image': [file: File]
}>()

// 预设颜色
const swatchColors = [
  '#000000', '#ffffff', '#ff0000', '#ff9900', '#ffff00',
  '#00ff00', '#00ffff', '#0000ff', '#9900ff',
]

// 工具栏按钮状态
const isActive = computed(() => ({
  bold: props.editor?.isActive('bold') || false,
  italic: props.editor?.isActive('italic') || false,
  strike: props.editor?.isActive('strike') || false,
  underline: props.editor?.isActive('underline') || false,
  bulletList: props.editor?.isActive('bulletList') || false,
  orderedList: props.editor?.isActive('orderedList') || false,
  taskList: props.editor?.isActive('taskList') || false,
  link: props.editor?.isActive('link') || false,
  codeBlock: props.editor?.isActive('codeBlock') || false,
  blockquote: props.editor?.isActive('blockquote') || false,
  alignLeft: props.editor?.isActive({ textAlign: 'left' }) || false,
  alignCenter: props.editor?.isActive({ textAlign: 'center' }) || false,
  alignRight: props.editor?.isActive({ textAlign: 'right' }) || false,
  alignJustify: props.editor?.isActive({ textAlign: 'justify' }) || false,
}))

// 标题下拉选项
const headingOptions = [
  { label: '正文', key: 'paragraph' },
  { label: '标题1', key: 'h1' },
  { label: '标题2', key: 'h2' },
  { label: '标题3', key: 'h3' },
  { label: '标题4', key: 'h4' },
  { label: '标题5', key: 'h5' },
  { label: '标题6', key: 'h6' },
]

// 当前标题级别
const currentHeading = computed(() => {
  if (props.editor?.isActive('heading', { level: 1 })) return '标题1'
  if (props.editor?.isActive('heading', { level: 2 })) return '标题2'
  if (props.editor?.isActive('heading', { level: 3 })) return '标题3'
  if (props.editor?.isActive('heading', { level: 4 })) return '标题4'
  if (props.editor?.isActive('heading', { level: 5 })) return '标题5'
  if (props.editor?.isActive('heading', { level: 6 })) return '标题6'
  return '正文'
})

// 表格下拉菜单
const tableOptions = [
  { label: '插入表格', key: 'insert' },
  { type: 'divider', key: 'd1' },
  { label: '前面插入列', key: 'addColBefore' },
  { label: '后面插入列', key: 'addColAfter' },
  { label: '删除列', key: 'deleteCol' },
  { type: 'divider', key: 'd2' },
  { label: '上面插入行', key: 'addRowBefore' },
  { label: '下面插入行', key: 'addRowAfter' },
  { label: '删除行', key: 'deleteRow' },
  { type: 'divider', key: 'd3' },
  { label: '合并单元格', key: 'merge' },
  { label: '拆分单元格', key: 'split' },
  { type: 'divider', key: 'd4' },
  { label: '删除表格', key: 'delete' },
]

// 操作函数
function handleHeadingSelect(key: string) {
  if (!props.editor) return
  if (key === 'paragraph') {
    props.editor.chain().focus().setParagraph().run()
  } else {
    const level = parseInt(key.replace('h', '')) as 1 | 2 | 3 | 4 | 5 | 6
    props.editor.chain().focus().toggleHeading({ level }).run()
  }
}

function handleTableSelect(key: string) {
  if (!props.editor) return
  switch (key) {
    case 'insert': props.editor.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run(); break
    case 'addColBefore': props.editor.chain().focus().addColumnBefore().run(); break
    case 'addColAfter': props.editor.chain().focus().addColumnAfter().run(); break
    case 'deleteCol': props.editor.chain().focus().deleteColumn().run(); break
    case 'addRowBefore': props.editor.chain().focus().addRowBefore().run(); break
    case 'addRowAfter': props.editor.chain().focus().addRowAfter().run(); break
    case 'deleteRow': props.editor.chain().focus().deleteRow().run(); break
    case 'merge': props.editor.chain().focus().mergeCells().run(); break
    case 'split': props.editor.chain().focus().splitCell().run(); break
    case 'delete': props.editor.chain().focus().deleteTable().run(); break
  }
}

function undo() { props.editor?.chain().focus().undo().run() }
function redo() { props.editor?.chain().focus().redo().run() }
function clearFormat() { props.editor?.chain().focus().clearNodes().unsetAllMarks().run() }
function toggleBold() { props.editor?.chain().focus().toggleBold().run() }
function toggleItalic() { props.editor?.chain().focus().toggleItalic().run() }
function toggleStrike() { props.editor?.chain().focus().toggleStrike().run() }
function toggleUnderline() { props.editor?.chain().focus().toggleUnderline().run() }
function toggleBulletList() { props.editor?.chain().focus().toggleBulletList().run() }
function toggleOrderedList() { props.editor?.chain().focus().toggleOrderedList().run() }
function toggleTaskList() { props.editor?.chain().focus().toggleTaskList().run() }
function toggleCodeBlock() { props.editor?.chain().focus().toggleCodeBlock().run() }
function toggleBlockquote() { props.editor?.chain().focus().toggleBlockquote().run() }
function setHorizontalRule() { props.editor?.chain().focus().setHorizontalRule().run() }
function setTextAlign(align: 'left' | 'center' | 'right' | 'justify') {
  props.editor?.chain().focus().setTextAlign(align).run()
}

function setTextColor(color: string) {
  emit('update:currentTextColor', color)
  props.editor?.chain().focus().setColor(color).run()
}

function setHighlightColor(color: string) {
  emit('update:currentHighlightColor', color)
  props.editor?.chain().focus().toggleHighlight({ color }).run()
}

function setLink() {
  const previousUrl = props.editor?.getAttributes('link').href
  const url = window.prompt('输入链接地址:', previousUrl)
  if (url === null) return
  if (url === '') {
    props.editor?.chain().focus().extendMarkRange('link').unsetLink().run()
    return
  }
  props.editor?.chain().focus().extendMarkRange('link').setLink({ href: url }).run()
}

function indent() {
  if (props.editor?.isActive('listItem')) {
    props.editor.chain().focus().sinkListItem('listItem').run()
  }
}

function outdent() {
  if (props.editor?.isActive('listItem')) {
    props.editor.chain().focus().liftListItem('listItem').run()
  }
}

function handleUploadChange(data: { fileList: UploadFileInfo[] }) {
  const file = data.fileList[0]?.file
  if (file) emit('upload-image', file)
}
</script>

<template>
  <div class="toolbar">
    <!-- 第一行：基础格式 -->
    <div class="toolbar-row">
      <n-space size="small" :wrap="false">
        <!-- 撤销重做 -->
        <n-button-group size="small">
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button @click="undo" :disabled="!editor?.can().undo()">↶</n-button>
            </template>
            撤销 (Ctrl+Z)
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button @click="redo" :disabled="!editor?.can().redo()">↷</n-button>
            </template>
            重做 (Ctrl+Y)
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button @click="clearFormat">清除格式</n-button>
            </template>
            清除格式
          </n-tooltip>
        </n-button-group>

        <n-divider vertical />

        <!-- 标题选择 -->
        <n-dropdown :options="headingOptions" @select="handleHeadingSelect" trigger="click">
          <n-button size="small" style="min-width: 80px">
            {{ currentHeading }} ▼
          </n-button>
        </n-dropdown>

        <n-divider vertical />

        <!-- 基础格式 -->
        <n-button-group size="small">
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.bold ? 'primary' : 'default'" @click="toggleBold">
                <strong>B</strong>
              </n-button>
            </template>
            加粗 (Ctrl+B)
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.italic ? 'primary' : 'default'" @click="toggleItalic">
                <em>I</em>
              </n-button>
            </template>
            斜体 (Ctrl+I)
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.underline ? 'primary' : 'default'" @click="toggleUnderline">
                <u>U</u>
              </n-button>
            </template>
            下划线 (Ctrl+U)
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.strike ? 'primary' : 'default'" @click="toggleStrike">
                <s>S</s>
              </n-button>
            </template>
            删除线
          </n-tooltip>
        </n-button-group>

        <n-divider vertical />

        <!-- 文字颜色 -->
        <n-tooltip trigger="hover">
          <template #trigger>
            <n-color-picker
              :value="currentTextColor"
              :swatches="swatchColors"
              size="small"
              :show-alpha="false"
              class="color-picker-btn"
              @update:value="setTextColor"
            >
              <template #label>
                <span class="color-btn text-color-btn">
                  <span class="text-icon">A</span>
                  <span class="color-bar" :style="{ background: currentTextColor }"></span>
                </span>
              </template>
            </n-color-picker>
          </template>
          文字颜色
        </n-tooltip>

        <!-- 高亮背景 -->
        <n-tooltip trigger="hover">
          <template #trigger>
            <n-color-picker
              :value="currentHighlightColor"
              :swatches="swatchColors"
              size="small"
              :show-alpha="false"
              class="color-picker-btn"
              @update:value="setHighlightColor"
            >
              <template #label>
                <span class="color-btn highlight-color-btn">
                  <span class="highlight-icon" :style="{ background: currentHighlightColor }">ab</span>
                </span>
              </template>
            </n-color-picker>
          </template>
          高亮背景
        </n-tooltip>

        <n-divider vertical />

        <!-- 对齐方式 -->
        <n-button-group size="small">
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.alignLeft ? 'primary' : 'default'" @click="setTextAlign('left')">≡</n-button>
            </template>
            左对齐
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.alignCenter ? 'primary' : 'default'" @click="setTextAlign('center')">≡</n-button>
            </template>
            居中
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.alignRight ? 'primary' : 'default'" @click="setTextAlign('right')">≡</n-button>
            </template>
            右对齐
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.alignJustify ? 'primary' : 'default'" @click="setTextAlign('justify')">≡</n-button>
            </template>
            两端对齐
          </n-tooltip>
        </n-button-group>
      </n-space>
    </div>

    <!-- 第二行：列表、插入、工具 -->
    <div class="toolbar-row">
      <n-space size="small" :wrap="false">
        <!-- 列表 -->
        <n-button-group size="small">
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.bulletList ? 'primary' : 'default'" @click="toggleBulletList">•</n-button>
            </template>
            无序列表
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.orderedList ? 'primary' : 'default'" @click="toggleOrderedList">1.</n-button>
            </template>
            有序列表
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.taskList ? 'primary' : 'default'" @click="toggleTaskList">☑</n-button>
            </template>
            任务列表
          </n-tooltip>
        </n-button-group>

        <n-button-group size="small">
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button @click="outdent">←</n-button>
            </template>
            减少缩进
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button @click="indent">→</n-button>
            </template>
            增加缩进
          </n-tooltip>
        </n-button-group>

        <n-divider vertical />

        <!-- 引用和代码 -->
        <n-button-group size="small">
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.blockquote ? 'primary' : 'default'" @click="toggleBlockquote">❝</n-button>
            </template>
            引用块
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button :type="isActive.codeBlock ? 'primary' : 'default'" @click="toggleCodeBlock">&lt;/&gt;</n-button>
            </template>
            代码块
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button @click="setHorizontalRule">─</n-button>
            </template>
            分割线
          </n-tooltip>
        </n-button-group>

        <n-divider vertical />

        <!-- 链接和图片 -->
        <n-tooltip trigger="hover">
          <template #trigger>
            <n-button size="small" :type="isActive.link ? 'primary' : 'default'" @click="setLink">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor">
                <path d="M3.9 12c0-1.71 1.39-3.1 3.1-3.1h4V7H7c-2.76 0-5 2.24-5 5s2.24 5 5 5h4v-1.9H7c-1.71 0-3.1-1.39-3.1-3.1zM8 13h8v-2H8v2zm9-6h-4v1.9h4c1.71 0 3.1 1.39 3.1 3.1s-1.39 3.1-3.1 3.1h-4V17h4c2.76 0 5-2.24 5-5s-2.24-5-5-5z"/>
              </svg>
            </n-button>
          </template>
          插入链接
        </n-tooltip>

        <n-upload :show-file-list="false" accept="image/*" :default-upload="false" @change="handleUploadChange">
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button size="small">
                <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor">
                  <path d="M21 19V5c0-1.1-.9-2-2-2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2zM8.5 13.5l2.5 3.01L14.5 12l4.5 6H5l3.5-4.5z"/>
                </svg>
              </n-button>
            </template>
            上传图片
          </n-tooltip>
        </n-upload>

        <!-- 表格 -->
        <n-dropdown :options="tableOptions" @select="handleTableSelect" trigger="click">
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-button size="small">表格 ▼</n-button>
            </template>
            表格操作
          </n-tooltip>
        </n-dropdown>

        <n-divider vertical />

        <div style="flex: 1"></div>

        <!-- 扩展（覆盖弹窗） -->
        <n-tooltip trigger="hover">
          <template #trigger>
            <n-button size="small" @click="$emit('toggle-expanded')">
              {{ isExpanded ? '收起' : '扩展' }}
            </n-button>
          </template>
          {{ isExpanded ? '收起编辑器 (ESC)' : '扩展到弹窗' }}
        </n-tooltip>

        <!-- 全屏 -->
        <n-tooltip trigger="hover">
          <template #trigger>
            <n-button size="small" @click="$emit('toggle-fullscreen')">
              {{ isFullscreen ? '退出全屏' : '全屏' }}
            </n-button>
          </template>
          {{ isFullscreen ? '退出全屏 (ESC)' : '全屏编辑' }}
        </n-tooltip>
      </n-space>
    </div>
  </div>
</template>

<style scoped>
.toolbar {
  border-bottom: 1px solid #e0e0e0;
  background: #fafafa;
  flex-shrink: 0;
}

.toolbar-row {
  padding: 6px 12px;
  border-bottom: 1px solid #f0f0f0;
}

.toolbar-row:last-child {
  border-bottom: none;
}

.color-picker-btn {
  margin-right: 4px;
}

.color-picker-btn :deep(.n-color-picker-trigger) {
  border: 1px solid #e0e0e0;
  border-radius: 3px;
  padding: 4px 8px;
  background: #fff;
  min-width: 32px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.color-picker-btn :deep(.n-color-picker-trigger:hover) {
  border-color: #18a058;
}

.color-btn {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  cursor: pointer;
}

.text-color-btn .text-icon {
  font-weight: bold;
  font-size: 14px;
  line-height: 1;
}

.text-color-btn .color-bar {
  width: 100%;
  height: 3px;
  margin-top: 1px;
  border-radius: 1px;
}

.highlight-color-btn .highlight-icon {
  font-size: 12px;
  font-weight: 500;
  padding: 1px 3px;
  border-radius: 2px;
  line-height: 1.2;
}
</style>
