<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NTooltip } from 'naive-ui'
import { usePermissionStore, type PermissionContext } from '@/stores/permission'

// Props 定义
const props = withDefaults(
  defineProps<{
    resource: string
    action: string
    context?: PermissionContext
    disabledReason?: string
    disabled?: boolean
  }>(),
  {
    disabledReason: '权限不足',
    disabled: false,
  }
)

const permissionStore = usePermissionStore()

// 计算是否有权限
const hasPermission = computed(() =>
  permissionStore.hasPermission(props.resource, props.action, props.context)
)

// 计算按钮是否禁用
const isDisabled = computed(() => props.disabled || !hasPermission.value)

// 计算 tooltip 内容
const tooltipContent = computed(() =>
  !hasPermission.value ? props.disabledReason : ''
)
</script>

<template>
  <NTooltip :disabled="hasPermission" placement="top">
    <template #trigger>
      <NButton
        v-bind="$attrs"
        :disabled="isDisabled"
        :class="{ 'permission-disabled': !hasPermission }"
      >
        <slot />
      </NButton>
    </template>
    {{ tooltipContent }}
  </NTooltip>
</template>

<!-- 样式使用全局定义的 .permission-disabled 类 (style.css) -->
