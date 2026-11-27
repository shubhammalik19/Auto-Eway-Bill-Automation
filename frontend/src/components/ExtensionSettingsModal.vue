<script setup>
import { reactive } from 'vue'
import {
  CONSIGNMENT_STATUSES,
  EXTENSION_REASONS,
  TRANSPORT_MODES,
  VEHICLE_TYPES,
} from '@/constants/ewaybill'

defineProps({
  open: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['close', 'apply'])

const reasonItems = [{ value: '__none__', label: '-- Keep Unselected --' }, ...EXTENSION_REASONS]
const scopeItems = [
  { value: 'selected', label: 'Selected Rows Only' },
  { value: 'all', label: 'All Grid Rows' },
]

const settings = reactive({
  default_reason: '99',
  default_remarks: 'Due to transit',
  consignment_status: 'In Transit',
  transit_type: 'Road',
  transport_mode: 'Road',
  vehicle_type: 'Regular',
  reuse_vehicle: true,
  reuse_trans_doc: true,
  target_scope: 'selected',
  overwrite_edited: false,
})

function handleApply() {
  emit('apply', {
    ...settings,
    default_reason: settings.default_reason === '__none__' ? '' : settings.default_reason,
  })
  emit('close')
}
</script>

<template>
  <UModal :open="open" title="Extension Settings" @update:open="!$event && emit('close')">
    <template #body>
      <div class="settings-grid">
        <label class="field">
          <span>Default Reason</span>
          <USelect v-model="settings.default_reason" :items="reasonItems" value-key="value" size="sm" />
        </label>

        <label class="field">
          <span>Default Remarks</span>
          <UInput v-model="settings.default_remarks" size="sm" placeholder="e.g. Due to transit" />
        </label>

        <label class="field">
          <span>Consignment Status</span>
          <USelect v-model="settings.consignment_status" :items="CONSIGNMENT_STATUSES" value-key="value" size="sm" />
        </label>

        <label class="field">
          <span>Transit Type</span>
          <USelect v-model="settings.transit_type" :items="['Road']" size="sm" />
        </label>

        <label class="field">
          <span>Transport Mode</span>
          <USelect v-model="settings.transport_mode" :items="TRANSPORT_MODES" value-key="value" size="sm" />
        </label>

        <label class="field">
          <span>Vehicle Type</span>
          <USelect v-model="settings.vehicle_type" :items="VEHICLE_TYPES" value-key="value" size="sm" />
        </label>

        <label class="field">
          <span>Apply To</span>
          <USelect v-model="settings.target_scope" :items="scopeItems" value-key="value" size="sm" />
        </label>
      </div>

      <div class="chk-list">
        <UCheckbox v-model="settings.reuse_vehicle" label="Reuse verified current vehicle number" />
        <UCheckbox v-model="settings.reuse_trans_doc" label="Reuse verified transport document info" />
        <UCheckbox v-model="settings.overwrite_edited" label="Overwrite manually edited cells" />
      </div>
    </template>

    <template #footer>
      <div class="flex justify-end gap-2 w-full">
        <UButton label="Cancel" variant="outline" color="neutral" size="sm" @click="emit('close')" />
        <UButton label="Apply Settings" icon="i-lucide-check" size="sm" @click="handleApply" />
      </div>
    </template>
  </UModal>
</template>

<style scoped>
.settings-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 0.8rem;
  margin-bottom: 1rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.28rem;
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.chk-list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
</style>
