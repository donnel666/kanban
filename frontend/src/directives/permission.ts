import type { Directive, DirectiveBinding } from 'vue'
import { usePermissionStore, type PermissionContext } from '@/stores/permission'

// 指令参数接口
export interface PermissionDirectiveValue {
  resource: string
  action: string
  context?: PermissionContext
  reason?: string
}

// 禁用样式类名
const DISABLED_CLASS = 'permission-disabled'

// 更新元素状态
function updateElementState(
  el: HTMLElement,
  hasPermission: boolean,
  reason?: string
): void {
  if (!hasPermission) {
    // 禁用元素
    el.setAttribute('disabled', 'true')
    el.classList.add(DISABLED_CLASS)

    // 添加 tooltip 说明原因
    el.setAttribute('title', reason || '权限不足')

    // 样式通过 CSS class 控制，避免被组件库覆盖
    // .permission-disabled 样式定义在 style.css 中
  } else {
    // 恢复元素
    el.removeAttribute('disabled')
    el.classList.remove(DISABLED_CLASS)
    el.removeAttribute('title')
  }
}

// v-permission 指令
export const vPermission: Directive<HTMLElement, PermissionDirectiveValue> = {
  mounted(el: HTMLElement, binding: DirectiveBinding<PermissionDirectiveValue>) {
    const { resource, action, context, reason } = binding.value
    const permissionStore = usePermissionStore()
    const hasPermission = permissionStore.hasPermission(resource, action, context)
    updateElementState(el, hasPermission, reason)
  },

  updated(el: HTMLElement, binding: DirectiveBinding<PermissionDirectiveValue>) {
    const { resource, action, context, reason } = binding.value
    const permissionStore = usePermissionStore()
    const hasPermission = permissionStore.hasPermission(resource, action, context)
    updateElementState(el, hasPermission, reason)
  },
}

export default vPermission
