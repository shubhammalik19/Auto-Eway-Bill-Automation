<script setup>
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import SummaryCard from '@/components/common/SummaryCard.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import PortalSessionStatus from '@/components/business/PortalSessionStatus.vue'
import AppDataTable from '@/components/tables/AppDataTable.vue'
import { useEwayBillStore } from '@/stores/ewayBillStore'
import { useConsolidatedEwayBillStore } from '@/stores/consolidatedEwayBillStore'
import { useOperationStore } from '@/stores/operationStore'
import { useSystemStore } from '@/stores/system'
import { formatDateTime } from '@/utils/formatters'

const router = useRouter()
const ewbStore = useEwayBillStore()
const cewbStore = useConsolidatedEwayBillStore()
const opStore = useOperationStore()
const systemStore = useSystemStore()

onMounted(async () => {
  await Promise.allSettled([
    ewbStore.loadSummary(),
    cewbStore.loadList(),
    opStore.loadAllOperations(),
  ])
})

const totalEwbs = computed(() => ewbStore.summary.total_records || 0)
const expiringEwbs = computed(() => ewbStore.summary.expiring_today || 0)
const pastValidity = computed(() => ewbStore.summary.past_validity || 0)
const activeEwbs = computed(() => Math.max(0, totalEwbs.value - pastValidity.value))
const extendedCount = computed(
  () => opStore.items.filter((i) => i.type === 'EWB Extension' && i.status === 'verified_success').length
)
const consolidatedCount = computed(() => cewbStore.total || cewbStore.items?.length || 0)

const recentCols = [
  { field: 'type', header: 'Operation' },
  { field: 'reference', header: 'Reference', mono: true },
  { field: 'status', header: 'Status' },
  { field: 'detail', header: 'Details', truncate: true },
  { field: 'created_at', header: 'Timestamp', mono: true },
]
</script>

<template>
  <div class="dash-page">
    <PageHeader title="Operations Overview" subtitle="Live GST E-Way Bill automation summary and quick actions">
      <template #actions>
        <PortalSessionStatus />
        <UButton label="Refresh" icon="i-lucide-refresh-cw" size="sm" variant="outline" color="neutral" :loading="systemStore.loading" @click="systemStore.checkHealth()" />
      </template>
    </PageHeader>

    <div class="stats-grid">
      <SummaryCard label="Total E-Way Bills" :value="totalEwbs" icon="i-lucide-list" tone="primary" />
      <SummaryCard label="Active E-Way Bills" :value="activeEwbs" icon="i-lucide-check-circle" tone="success" />
      <SummaryCard label="Expiring Today" :value="expiringEwbs" icon="i-lucide-clock" tone="warn" />
      <SummaryCard label="Extended EWBs" :value="extendedCount" icon="i-lucide-calendar-plus" tone="info" />
      <SummaryCard label="Consolidated EWBs" :value="consolidatedCount" icon="i-lucide-folder" />
    </div>

    <div class="app-card">
      <div class="section-head">
        <h3>Quick Actions</h3>
      </div>
      <div class="quick-actions">
        <UButton label="Sync Expiring EWBs" icon="i-lucide-refresh-cw" size="sm" @click="router.push({ name: 'expiring-ewaybills' })" />
        <UButton label="Bulk Extension" icon="i-lucide-calendar-plus" size="sm" variant="outline" color="neutral" @click="router.push({ name: 'bulk-extension' })" />
        <UButton label="Part-B Vehicle Update" icon="i-lucide-truck" size="sm" variant="outline" color="neutral" @click="router.push({ name: 'vehicle-update' })" />
        <UButton label="Generate Consolidated EWB" icon="i-lucide-plus-circle" size="sm" variant="outline" color="neutral" @click="router.push({ name: 'cewb-generation' })" />
        <UButton label="Assigned EWBs Sync" icon="i-lucide-map-pin" size="sm" variant="outline" color="neutral" @click="router.push({ name: 'assigned-ewaybills' })" />
      </div>
    </div>

    <div class="app-card">
      <div class="section-head">
        <h3>Recent Operations</h3>
        <UButton label="View All" variant="ghost" size="sm" @click="router.push({ name: 'operations' })" />
      </div>
      <AppDataTable
        :value="opStore.items.slice(0, 10)"
        :columns="recentCols"
        :loading="opStore.loading"
        :paginator="false"
        :show-column-selector="false"
        :show-export="false"
        scroll-height="320px"
      >
        <template #cell-status="{ value }">
          <StatusBadge :status="value" />
        </template>
        <template #cell-created_at="{ value }">
          <span class="mono">{{ formatDateTime(value) }}</span>
        </template>
      </AppDataTable>
    </div>
  </div>
</template>

<style scoped>
.dash-page {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  min-width: 0;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
  gap: 0.75rem;
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.75rem;
}

.section-head h3 {
  font-size: 0.94rem;
  font-weight: 600;
}

.quick-actions {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}
</style>
