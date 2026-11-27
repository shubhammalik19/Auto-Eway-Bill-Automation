<script setup>
import { reactive, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import { EXTENSION_REASONS } from '@/constants/ewaybill'
import { useSettingsStore } from '@/stores/settingsStore'
import { useUiStore } from '@/stores/uiStore'

const settingsStore = useSettingsStore()
const uiStore = useUiStore()
const saved = ref(false)

const form = reactive({
  defaultPageSize: settingsStore.preferences.defaultPageSize,
  defaultExtensionReason: settingsStore.preferences.defaultExtensionReason,
  defaultExtensionRemarks: settingsStore.preferences.defaultExtensionRemarks,
  compactTables: settingsStore.preferences.compactTables,
})

function handleSave() {
  settingsStore.savePreferences(form)
  saved.value = true
  uiStore.pushNotification('success', 'Settings saved', 'Preferences updated for this workspace.')
}
</script>

<template>
  <div class="settings-page">
    <PageHeader title="Application Settings" subtitle="Configure UI theme, table density, and default extension parameters" />

    <UAlert v-if="saved" color="success" variant="subtle" title="Preferences saved" close @update:open="!$event && (saved = false)" />

    <div class="app-card settings-card">
      <div class="setting-row">
        <div>
          <strong>Dark Mode</strong>
          <p class="text-muted">Switch between light and dark enterprise themes.</p>
        </div>
        <USwitch :model-value="uiStore.darkMode" @update:model-value="uiStore.toggleDarkMode()" />
      </div>

      <div class="setting-row">
        <div>
          <strong>Default Table Page Size</strong>
          <p class="text-muted">Rows loaded per page on master listings.</p>
        </div>
        <USelect v-model="form.defaultPageSize" :items="[10, 20, 50, 100]" size="sm" />
      </div>

      <div class="setting-row">
        <div>
          <strong>Default Extension Reason</strong>
          <p class="text-muted">Pre-selected reason when preparing bulk extensions.</p>
        </div>
        <USelect v-model="form.defaultExtensionReason" :items="EXTENSION_REASONS" value-key="value" size="sm" />
      </div>

      <div class="setting-row">
        <div>
          <strong>Default Extension Remarks</strong>
          <p class="text-muted">Default remarks applied to prepared rows.</p>
        </div>
        <UInput v-model="form.defaultExtensionRemarks" size="sm" />
      </div>

      <div class="settings-actions">
        <UButton label="Save Preferences" icon="i-lucide-check" size="sm" @click="handleSave" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.settings-page {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  max-width: 760px;
}

.settings-card {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.setting-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding-bottom: 0.85rem;
  border-bottom: 1px solid var(--border-color);
}

.settings-actions {
  display: flex;
  justify-content: flex-end;
}
</style>
