import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useUiStore = defineStore('ui', () => {
  const sidebarCollapsed = ref(false)
  const mobileMenuOpen = ref(false)
  const darkMode = ref(localStorage.getItem('eway_dark_mode') === '1')
  const notifications = ref([])

  function applyThemeClass() {
    document.documentElement.classList.toggle('dark', darkMode.value)
    document.documentElement.classList.toggle('app-dark', darkMode.value)
  }

  function toggleDarkMode() {
    darkMode.value = !darkMode.value
    localStorage.setItem('eway_dark_mode', darkMode.value ? '1' : '0')
    applyThemeClass()
  }

  function toggleSidebar() {
    sidebarCollapsed.value = !sidebarCollapsed.value
  }

  function pushNotification(severity, title, detail = '') {
    notifications.value.unshift({
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      severity,
      title,
      detail,
      timestamp: new Date().toISOString(),
      read: false,
    })
    if (notifications.value.length > 50) {
      notifications.value = notifications.value.slice(0, 50)
    }
  }

  function markAllRead() {
    notifications.value.forEach((n) => {
      n.read = true
    })
  }

  function clearNotifications() {
    notifications.value = []
  }

  applyThemeClass()

  return {
    sidebarCollapsed,
    mobileMenuOpen,
    darkMode,
    notifications,
    toggleDarkMode,
    toggleSidebar,
    pushNotification,
    markAllRead,
    clearNotifications,
  }
})

