import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getSystemStatus } from '@/api/system'

export const useSystemStore = defineStore('system', () => {
  // 系统是否已激活
  const activated = ref<boolean | null>(null)
  // 是否正在检查激活状态
  const checking = ref(false)

  // 检查系统激活状态
  async function checkActivationStatus(): Promise<boolean> {
    // 如果已经知道状态，直接返回
    if (activated.value !== null) {
      return activated.value
    }

    checking.value = true
    try {
      const response = await getSystemStatus()
      if (response.data.code === 0) {
        activated.value = response.data.data.activated
        return activated.value
      }
      return false
    } catch {
      return false
    } finally {
      checking.value = false
    }
  }

  // 设置激活状态
  function setActivated(status: boolean) {
    activated.value = status
  }

  // 重置状态（用于强制重新检查）
  function resetStatus() {
    activated.value = null
  }

  return {
    activated,
    checking,
    checkActivationStatus,
    setActivated,
    resetStatus
  }
})
