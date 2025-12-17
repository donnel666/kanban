import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useAppStore = defineStore('app', () => {
  // 应用加载状态
  const loading = ref(false)

  // 设置加载状态
  function setLoading(value: boolean) {
    loading.value = value
  }

  return {
    loading,
    setLoading
  }
})
