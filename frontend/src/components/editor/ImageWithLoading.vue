<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { NodeViewWrapper } from '@tiptap/vue-3'

const props = defineProps<{
  node: {
    attrs: {
      src: string
      alt?: string
      title?: string
    }
  }
}>()

const loading = ref(true)
const error = ref(false)
const imgRef = ref<HTMLImageElement | null>(null)

function handleLoad() {
  loading.value = false
  error.value = false
}

function handleError() {
  loading.value = false
  error.value = true
}

// 检查图片是否已经缓存加载完成
function checkImageLoaded() {
  if (imgRef.value?.complete && imgRef.value.naturalWidth > 0) {
    loading.value = false
  }
}

onMounted(() => {
  checkImageLoaded()
})

// 当src变化时重置状态
watch(() => props.node.attrs.src, () => {
  loading.value = true
  error.value = false
})
</script>

<template>
  <NodeViewWrapper class="image-wrapper" as="span">
    <!-- 加载占位动画 -->
    <div v-if="loading" class="image-placeholder">
      <div class="image-skeleton-base">
        <div class="skeleton-shimmer-layer"></div>
        <div class="skeleton-loading-icon">
          <svg viewBox="0 0 24 24" width="32" height="32">
            <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" fill="none" stroke-dasharray="31.4" stroke-dashoffset="10">
              <animateTransform attributeName="transform" type="rotate" from="0 12 12" to="360 12 12" dur="1s" repeatCount="indefinite"/>
            </circle>
          </svg>
        </div>
      </div>
    </div>

    <!-- 加载失败提示 -->
    <div v-if="error && !loading" class="image-error-base">
      <svg viewBox="0 0 24 24" width="24" height="24" fill="#999" class="image-error-icon">
        <path d="M21 19V5c0-1.1-.9-2-2-2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2zM8.5 13.5l2.5 3.01L14.5 12l4.5 6H5l3.5-4.5z"/>
      </svg>
      <span class="image-error-text">图片加载失败</span>
    </div>

    <!-- 实际图片 -->
    <img
      ref="imgRef"
      :src="node.attrs.src"
      :alt="node.attrs.alt || ''"
      :title="node.attrs.title || ''"
      :class="{ 'image-loaded': !loading && !error, 'image-hidden': loading || error }"
      @load="handleLoad"
      @error="handleError"
    />
  </NodeViewWrapper>
</template>

<style>
@import '@/styles/image-skeleton.css';
</style>

<style scoped>
.image-wrapper {
  display: inline-block;
  position: relative;
  max-width: 100%;
  margin: 0.5em 0;
}

.image-placeholder {
  display: block;
  min-width: 200px;
  min-height: 120px;
  max-width: 100%;
  border-radius: 4px;
  overflow: hidden;
}

.image-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
  pointer-events: none;
}

.image-loaded {
  display: block;
  max-width: 100%;
  height: auto;
  border-radius: 4px;
  cursor: zoom-in;
  transition: opacity 0.3s ease;
}
</style>
