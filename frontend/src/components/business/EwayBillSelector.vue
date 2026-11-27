<script setup>
import AppDataTable from '@/components/tables/AppDataTable.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { formatDateTime } from '@/utils/formatters'

defineProps({
  items: { type: Array, default: () => [] },
  selection: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['update:selection'])

const columns = [
  { field: 'ewb_number', header: 'EWB Number', mono: true, sortable: true },
  { field: 'doc_number', header: 'Doc No', sortable: true },
  { field: 'vehicle_number', header: 'Vehicle', mono: true },
  { field: 'to_gstin_info', header: 'Party', truncate: true },
  { field: 'valid_until', header: 'Valid Until', mono: true, sortable: true },
  { field: 'validity_status', header: 'Status' },
]
</script>

<template>
  <AppDataTable
    :value="items"
    :columns="columns"
    :selection="selection"
    :loading="loading"
    selectable
    data-key="ewb_number"
    :show-export="false"
    @update:selection="emit('update:selection', $event)"
  >
    <template #cell-valid_until="{ value }">
      <span class="mono">{{ formatDateTime(value) }}</span>
    </template>
    <template #cell-validity_status="{ value }">
      <StatusBadge :status="value || 'active'" />
    </template>
  </AppDataTable>
</template>

