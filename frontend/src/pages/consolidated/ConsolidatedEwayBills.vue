<script setup>
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PageToolbar from '@/components/common/PageToolbar.vue'
import DateRangeFilter from '@/components/common/DateRangeFilter.vue'
import SummaryCard from '@/components/common/SummaryCard.vue'
import SearchInput from '@/components/common/SearchInput.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppDataTable from '@/components/tables/AppDataTable.vue'
import RecordDetailsDrawer from '@/components/dialogs/RecordDetailsDrawer.vue'
import { useConsolidatedEwayBillStore } from '@/stores/consolidatedEwayBillStore'
import { formatDateTime } from '@/utils/formatters'

const store = useConsolidatedEwayBillStore()

function toIsoDate(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const today = new Date()
const fromDate = ref(toIsoDate(today))
const toDate = ref(toIsoDate(today))
const activeDetail = ref(null)

onMounted(async () => {
  await Promise.all([store.loadLatestJob(), store.loadList()])
})

const hasRetryableBatches = computed(() =>
  Boolean(store.currentJob?.batches?.some((b) => ['failed', 'cancelled', 'pending'].includes(b.status)))
)

const columns = [
  { field: 'cewb_number', header: 'CEWB Number', mono: true, sortable: true },
  { field: 'vehicle_number', header: 'Vehicle', mono: true, sortable: true },
  { field: 'from_place', header: 'From Place', truncate: true },
  { field: 'cewb_date', header: 'CEWB Date', mono: true, sortable: true },
  { field: 'ewb_count', header: 'EWBs', sortable: true },
  { field: 'status', header: 'Status' },
]

function handlePage(event) {
  store.page = event.page + 1
  store.pageSize = event.rows
  store.loadList()
}

async function openDetail(row) {
  activeDetail.value = row
  try {
    activeDetail.value = await store.loadDetail(row.id)
  } catch {
    // Keep row summary
  }
}
</script>

<template>
  <div class="cewb-page">
    <PageHeader title="Consolidated E-Way Bills" subtitle="Five-day date-range synchronization from ConsReport.aspx?id=1">
      <template #actions>
        <UButton v-if="store.syncing" label="Cancel" color="error" size="sm" @click="store.cancelCurrentJob()" />
        <UButton v-if="hasRetryableBatches && !store.syncing" label="Resume Incomplete" variant="outline" color="neutral" size="sm" @click="store.retryFailedBatches()" />
        <UButton label="Sync Date Range" icon="i-lucide-refresh-cw" size="sm" :loading="store.syncing" @click="store.runSync(fromDate, toDate)" />
      </template>
    </PageHeader>

    <div class="app-card sync-bar">
      <DateRangeFilter v-model:from-date="fromDate" v-model:to-date="toDate" />
    </div>

    <div v-if="store.currentJob" class="stats-grid">
      <SummaryCard label="Job Status" :value="store.currentJob.status" />
      <SummaryCard label="Batches" :value="`${store.currentJob.completed_batches}/${store.currentJob.total_batches}`" tone="info" />
      <SummaryCard label="Fetched" :value="store.currentJob.total_fetched ?? 0" tone="success" />
    </div>

    <UProgress v-if="store.syncing && store.currentJob?.total_batches" :model-value="Math.round((store.currentJob.completed_batches / store.currentJob.total_batches) * 100)" />

    <UAlert
      v-if="store.notification"
      :color="store.notification.type === 'success' ? 'success' : 'error'"
      variant="subtle"
      :description="store.notification.message"
      close
      @update:open="!$event && store.clearNotification()"
    />

    <div class="app-card">
      <PageToolbar>
        <template #left>
          <SearchInput v-model="store.filters.q" placeholder="Search CEWB or Vehicle..." @search="store.loadList()" />
        </template>
      </PageToolbar>

      <AppDataTable
        :value="store.items"
        :columns="columns"
        :loading="store.loading"
        lazy
        :rows="store.pageSize"
        :total-records="store.total"
        :first="(store.page - 1) * store.pageSize"
        export-filename="consolidated-ewaybills.csv"
        @page="handlePage"
      >
        <template #cell-cewb_date="{ value }">
          <span class="mono">{{ formatDateTime(value) }}</span>
        </template>
        <template #cell-status="{ value }">
          <StatusBadge :status="value || 'active'" />
        </template>
        <template #actions="{ data }">
          <UButton icon="i-lucide-eye" variant="ghost" color="neutral" size="xs" @click="openDetail(data)" />
        </template>
      </AppDataTable>
    </div>

    <RecordDetailsDrawer :open="Boolean(activeDetail)" title="Consolidated EWB Details" @close="activeDetail = null">
      <div v-if="activeDetail" class="cewb-detail">
        <div><strong>CEWB No:</strong> <span class="mono">{{ activeDetail.cewb_number }}</span></div>
        <div><strong>Vehicle:</strong> <span class="mono">{{ activeDetail.vehicle_number || '-' }}</span></div>
        <div><strong>From Place:</strong> {{ activeDetail.from_place || '-' }}</div>
        <div><strong>Date:</strong> <span class="mono">{{ formatDateTime(activeDetail.cewb_date) }}</span></div>
        <h4 class="sub-head">Linked Individual E-Way Bills</h4>
        <div v-if="!activeDetail.ewb_items?.length" class="text-muted">No individual EWBs recorded.</div>
        <div v-for="item in activeDetail.ewb_items || []" :key="item.id || item.ewb_number" class="linked-ewb mono">
          {{ item.ewb_number }}
        </div>
      </div>
    </RecordDetailsDrawer>
  </div>
</template>

<style scoped>
.cewb-page {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  min-width: 0;
}

.sync-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 0.75rem;
}

.cewb-detail { display: grid; gap: 0.6rem; font-size: 0.85rem; }
.sub-head { margin-top: 0.5rem; font-size: 0.88rem; font-weight: 700; }

.linked-ewb {
  padding: 0.35rem 0.5rem;
  background: var(--bg-subtle);
  border-radius: var(--radius-sm);
}
</style>
