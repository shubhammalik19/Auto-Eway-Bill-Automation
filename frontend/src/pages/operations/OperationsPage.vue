<script setup>
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PageToolbar from '@/components/common/PageToolbar.vue'
import SearchInput from '@/components/common/SearchInput.vue'
import SummaryCard from '@/components/common/SummaryCard.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppDataTable from '@/components/tables/AppDataTable.vue'
import RecordDetailsDrawer from '@/components/dialogs/RecordDetailsDrawer.vue'
import { useOperationStore } from '@/stores/operationStore'
import { formatDateTime } from '@/utils/formatters'

const opStore = useOperationStore()
const searchQuery = ref('')
const typeFilter = ref('__all__')
const statusFilter = ref('__all__')
const selectedOp = ref(null)

onMounted(() => {
  opStore.loadAllOperations()
})

const typeOptions = [
  { label: 'All Types', value: '__all__' },
  { label: 'Expiring Sync', value: 'Expiring Sync' },
  { label: 'Assigned Sync', value: 'Assigned Sync' },
  { label: 'EWB Extension', value: 'EWB Extension' },
  { label: 'Part-B Update', value: 'Part-B Update' },
  { label: 'CEWB Generation', value: 'CEWB Generation' },
]

const statusOptions = [
  { label: 'All Statuses', value: '__all__' },
  { label: 'Success', value: 'verified_success' },
  { label: 'Completed', value: 'completed' },
  { label: 'Failed', value: 'failed' },
  { label: 'Uncertain', value: 'uncertain' },
]

const filteredItems = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return opStore.items.filter((item) => {
    if (typeFilter.value !== '__all__' && item.type !== typeFilter.value) return false
    if (statusFilter.value !== '__all__' && item.status !== statusFilter.value) return false
    if (q) {
      const hay = `${item.reference} ${item.detail} ${item.type}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
})

const counts = computed(() => {
  const all = opStore.items
  const ok = all.filter((i) => i.status === 'verified_success' || i.status === 'completed').length
  const failed = all.filter((i) => i.status === 'failed' || i.status === 'uncertain').length
  return { total: all.length, ok, failed, pending: all.length - ok - failed }
})

const columns = [
  { field: 'type', header: 'Operation Type', sortable: true },
  { field: 'reference', header: 'Reference', mono: true, sortable: true },
  { field: 'records_count', header: 'Records', sortable: true },
  { field: 'status', header: 'Status', sortable: true },
  { field: 'detail', header: 'Details / Portal Response', truncate: true },
  { field: 'created_at', header: 'Timestamp', mono: true, sortable: true },
]
</script>

<template>
  <div class="ops-page">
    <PageHeader title="Operations Log" subtitle="Unified history across syncs, extensions, vehicle updates, and CEWB generation">
      <template #actions>
        <UButton label="Refresh" icon="i-lucide-refresh-cw" size="sm" variant="outline" color="neutral" :loading="opStore.loading" @click="opStore.loadAllOperations()" />
      </template>
    </PageHeader>

    <div class="stats-grid">
      <SummaryCard label="Total Logged" :value="counts.total" />
      <SummaryCard label="Succeeded" :value="counts.ok" tone="success" />
      <SummaryCard label="Failed / Uncertain" :value="counts.failed" tone="danger" />
      <SummaryCard label="Pending / Running" :value="counts.pending" tone="info" />
    </div>

    <div class="app-card">
      <PageToolbar>
        <template #left>
          <SearchInput v-model="searchQuery" placeholder="Search EWB, Job #, or response..." />
          <USelect v-model="typeFilter" :items="typeOptions" value-key="value" size="sm" />
          <USelect v-model="statusFilter" :items="statusOptions" value-key="value" size="sm" />
        </template>
      </PageToolbar>

      <AppDataTable
        :value="filteredItems"
        :columns="columns"
        :loading="opStore.loading"
        export-filename="operations-log.csv"
      >
        <template #cell-status="{ value }">
          <StatusBadge :status="value" />
        </template>
        <template #cell-created_at="{ value }">
          <span class="mono">{{ formatDateTime(value) }}</span>
        </template>
        <template #actions="{ data }">
          <UButton icon="i-lucide-eye" variant="ghost" color="neutral" size="xs" title="Inspect details" @click="selectedOp = data" />
        </template>
      </AppDataTable>
    </div>

    <RecordDetailsDrawer :open="Boolean(selectedOp)" title="Operation Details" @close="selectedOp = null">
      <div v-if="selectedOp" class="op-detail">
        <div><strong>Type:</strong> {{ selectedOp.type }}</div>
        <div><strong>Reference:</strong> <span class="mono">{{ selectedOp.reference }}</span></div>
        <div><strong>Status:</strong> <StatusBadge :status="selectedOp.status" /></div>
        <div><strong>Records:</strong> {{ selectedOp.records_count }}</div>
        <div><strong>Timestamp:</strong> <span class="mono">{{ formatDateTime(selectedOp.created_at) }}</span></div>
        <div><strong>Portal Response / Detail:</strong><p class="text-muted">{{ selectedOp.detail }}</p></div>
      </div>
    </RecordDetailsDrawer>
  </div>
</template>

<style scoped>
.ops-page {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  min-width: 0;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 0.75rem;
}

.op-detail {
  display: grid;
  gap: 0.75rem;
  font-size: 0.86rem;
}
</style>
