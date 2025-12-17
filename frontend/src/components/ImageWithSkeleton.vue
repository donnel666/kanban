<script setup lang="ts">
import { ref, onMounted, watch, computed } from 'vue'
import { NImage } from 'naive-ui'

// 加载占位符URL（与resource store保持一致）
const LOADING_PLACEHOLDER = 'loading://placeholder'

const props = defineProps<{
  src: string
  alt?: string
  width?: number | string
  height?: number | string
  objectFit?: 'contain' | 'cover' | 'fill' | 'none' | 'scale-down'
  previewSrc?: string
  previewDisabled?: boolean
}>()

const loading = ref(true)
const error = ref(false)

const containerStyle = computed(() => ({
  width: typeof props.width === 'number' ? `${props.width}px` : props.width,
  height: typeof props.height === 'number' ? `${props.height}px` : props.height,
}))

// 判断是否是加载占位符
const isPlaceholder = computed(() => props.src === LOADING_PLACEHOLDER || !props.src)

function handleLoad() {
  loading.value = false
  error.value = false
}

function handleError() {
  loading.value = false
  error.value = true
}

// 预加载图片
function preloadImage(src: string) {
  // 如果是占位符，保持加载状态
  if (src === LOADING_PLACEHOLDER || !src) {
    loading.value = true
    error.value = false
    return
  }

  loading.value = true
  error.value = false

  const img = new Image()

  // 如果已经缓存，同步检查并处理
  // 注意：必须在设置 src 之前检查，因为设置 src 后会触发异步加载
  img.onload = handleLoad
  img.onerror = handleError
  img.src = src

  // 对于已缓存的图片，complete 会在 src 设置后立即为 true
  // 此时 onload 可能已经被同步调用（或即将被调用），我们直接检查状态
  if (img.complete && img.naturalWidth > 0) {
    // 图片已缓存，直接调用 handleLoad 确保状态一致
    // handleLoad 是幂等的，多次调用不会有问题
    handleLoad()
  }
}

onMounted(() => {
  preloadImage(props.src)
})

// 当src变化时重新加载
watch(() => props.src, (newSrc) => {
  preloadImage(newSrc)
})
</script>

<template>
  <div class="image-skeleton-wrapper" :style="containerStyle">
    <!-- 加载占位动画 -->
    <div v-if="loading || isPlaceholder" class="image-skeleton-placeholder">
      <div class="image-skeleton-base">
        <div class="skeleton-shimmer-layer"></div>
        <div class="skeleton-loading-icon">
          <svg viewBox="0 0 24 24" width="24" height="24" class="spinner-icon">
            <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" fill="none" stroke-dasharray="31.4" stroke-dashoffset="10">
              <animateTransform attributeName="transform" type="rotate" from="0 12 12" to="360 12 12" dur="1s" repeatCount="indefinite"/>
            </circle>
          </svg>
        </div>
      </div>
    </div>

    <!-- 加载失败提示 -->
    <div v-else-if="error" class="image-error-base">
      <svg viewBox="0 0 24 24" width="24" height="24" fill="#999" class="image-error-icon">
        <path d="M21 19V5c0-1.1-.9-2-2-2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2zM8.5 13.5l2.5 3.01L14.5 12l4.5 6H5l3.5-4.5z"/>
      </svg>
    </div>

    <!-- 实际图片（使用 naive-ui 的 NImage 支持预览） -->
    <n-image
      v-else
      :src="src"
      :alt="alt"
      :width="width"
      :height="height"
      :object-fit="objectFit"
      :preview-src="previewSrc || src"
      :preview-disabled="previewDisabled"
      class="skeleton-image-loaded"
    />
  </div>
</template>

<style>
@import '@/styles/image-skeleton.css';
</style>

<style scoped>
.image-skeleton-wrapper {
  position: relative;
  display: inline-block;
  overflow: hidden;
  border-radius: 4px;
  background: #f5f5f5;
}

.image-skeleton-placeholder {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.skeleton-image-loaded {
  display: block;
  width: 100%;
  height: 100%;
}

.skeleton-image-loaded :deep(img) {
  border-radius: 4px;
  transition: opacity 0.3s ease;
}
</style>
