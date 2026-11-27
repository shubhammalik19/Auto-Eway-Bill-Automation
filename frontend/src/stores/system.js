import { defineStore } from 'pinia'
import { ref } from 'vue'
import { fetchHealthStatus } from '@/services/healthService'

export const useSystemStore = defineStore('system', () => {
  const health = ref(null)
  const loading = ref(false)
  const error = ref(null)

  async function checkHealth() {
    loading.value = true
    error.value = null
    try {
      health.value = await fetchHealthStatus()
    } catch (err) {
      error.value = err.message
      health.value = null
    } finally {
      loading.value = false
    }
  }

  return {
    health,
    loading,
    error,
    checkHealth,
  }
})

