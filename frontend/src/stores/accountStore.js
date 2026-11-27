import { defineStore } from 'pinia'
import { computed } from 'vue'
import { useAuthStore } from './authStore'

export const useAccountStore = defineStore('account', () => {
  const authStore = useAuthStore()

  const activeAccount = computed(() => authStore.account || null)
  const username = computed(() => authStore.account?.username || '')
  const gstin = computed(() => authStore.account?.gstin || '')
  const sessionStatus = computed(() => authStore.sessionStatus || 'unauthenticated')
  const isAuthenticated = computed(() => authStore.isAuthenticated)

  async function refreshAccountSession() {
    return await authStore.checkSession()
  }

  return {
    activeAccount,
    username,
    gstin,
    sessionStatus,
    isAuthenticated,
    refreshAccountSession,
  }
})

