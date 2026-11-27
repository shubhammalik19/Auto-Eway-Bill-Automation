import { defineStore } from 'pinia'
import { reactive } from 'vue'

export const useSettingsStore = defineStore('settings', () => {
  const preferences = reactive({
    defaultPageSize: Number(localStorage.getItem('eway_page_size') || 20),
    defaultExtensionReason: localStorage.getItem('eway_ext_reason') || '99',
    defaultExtensionRemarks: localStorage.getItem('eway_ext_remarks') || 'Due to transit',
    compactTables: localStorage.getItem('eway_compact_tables') !== '0',
  })

  function savePreferences(next) {
    Object.assign(preferences, next)
    localStorage.setItem('eway_page_size', String(preferences.defaultPageSize))
    localStorage.setItem('eway_ext_reason', preferences.defaultExtensionReason)
    localStorage.setItem('eway_ext_remarks', preferences.defaultExtensionRemarks)
    localStorage.setItem('eway_compact_tables', preferences.compactTables ? '1' : '0')
  }

  return {
    preferences,
    savePreferences,
  }
})

