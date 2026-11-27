<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PageToolbar from '@/components/common/PageToolbar.vue'
import DateRangeFilter from '@/components/common/DateRangeFilter.vue'
import SummaryCard from '@/components/common/SummaryCard.vue'
import SearchInput from '@/components/common/SearchInput.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppDataTable from '@/components/tables/AppDataTable.vue'
import { useEwayBillStore } from '@/stores/ewayBillStore'
import { formatDateTime } from '@/utils/formatters'

const store = useEwayBillStore()

function toIsoDate(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const now = new Date()
const fromDate = ref(toIsoDate(new Date(now.getFullYear(), now.getMonth(), 1)))
const toDate = ref(toIsoDate(now))
const dateBasis = ref('assign_date')
const selectedStateValues = ref([])

onMounted(async () => {
  await Promise.all([store.loadStateGroups(), store.loadLatestAssignedJob(), store.loadList()])
  selectedStateValues.value = store.stateGroups.map((s) => s.value)
})

watch(
  () => store.stateGroups,
  (groups) => {
    if (groups.length && !selectedStateValues.value.length) {
      selectedStateValues.value = groups.map((s) => s.value)
    }
  }
)

const dateBasisOptions = [
  { label: 'Assign Date', value: 'assign_date' },
  { label: 'EWB Date', value: 'ewb_date' },
]

const hasIncompleteBatches = computed(() =>
  Boolean(store.assignedJob?.batches?.some((b) => ['failed', 'cancelled', 'pending'].includes(b.status)))
)

const columns = [
  { field: 'ewb_number', header: 'EWB Number', mono: true, sortable: true },
  { field: 'doc_number', header: 'Doc No' },
  { field: 'vehicle_number', header: 'Vehicle', mono: true },
  { field: 'to_gstin_info', header: 'Party', truncate: true },
  { field: 'valid_until', header: 'Valid Until', mono: true },
  { field: 'validity_status', header: 'Status' },
]

async function handleSync() {
  const selectedStates = store.stateGroups.filter((s) => selectedStateValues.value.includes(s.value))
  await store.runAssignedSync({
    fromDate: fromDate.value,
    toDate: toDate.value,
    dateBasis: dateBasis.value,
    selectedStates,
  })
}

function handlePage(event) {
  store.page = event.page + 1
  store.pageSize = event.rows
  store.loadList()
}
</script>

<template>
  <div class="assigned-page">
    <PageHeader title="Assigned E-Way Bills — All States Sync" subtitle="Five-day batch sync across selected state groups on ConsReport_assignTrn.aspx">
      <template #actions>
        <UButton v-if="store.assignedSyncing" label="Cancel" color="error" size="sm" @click="store.cancelCurrentAssignedSync()" />
        <UButton v-if="hasIncompleteBatches && !store.assignedSyncing" label="Resume Incomplete" variant="outline" color="neutral" size="sm" @click="store.resumeOrRetryAssignedSync()" />
        <UButton label="Start Bulk Sync" icon="i-lucide-refresh-cw" size="sm" :loading="store.assignedSyncing" :disabled="!selectedStateValues.length" @click="handleSync" />
      </template>
    </PageHeader>

    <div class="app-card sync-config">
      <USelectMenu
        v-model="selectedStateValues"
        :items="store.stateGroups"
        value-key="value"
        label-key="name"
        multiple
        placeholder="Select State Groups"
        size="sm"
        class="min-w-[220px]"
      />
      <USelect v-model="dateBasis" :items="dateBasisOptions" value-key="value" size="sm" />
      <DateRangeFilter v-model:from-date="fromDate" v-model:to-date="toDate" />
    </div>

    <div v-if="store.assignedJob" class="stats-grid">
      <SummaryCard label="Job Status" :value="store.assignedJob.status" />
      <SummaryCard label="Completed Batches" :value="`${store.assignedJob.completed_batches}/${store.assignedJob.total_batches}`" tone="info" />
      <SummaryCard label="Records Fetched" :value="store.assignedJob.total_fetched ?? 0" tone="success" />
    </div>

    <UProgress v-if="store.assignedSyncing && store.assignedJob?.total_batches" :model-value="Math.round((store.assignedJob.completed_batches / store.assignedJob.total_batches) * 100)" />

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
          <SearchInput v-model="store.filters.q" placeholder="Filter synced E-Way Bills..." @search="store.loadList()" />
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
        export-filename="assigned-ewaybills.csv"
        @page="handlePage"
      >
        <template #cell-valid_until="{ value }">
          <span class="mono">{{ formatDateTime(value) }}</span>
        </template>
        <template #cell-validity_status="{ value }">
          <StatusBadge :status="value || 'active'" />
        </template>
      </AppDataTable>
    </div>
  </div>
</template>

<style scoped>
.assigned-page {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  min-width: 0;
}

.sync-config {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 0.75rem;
}
</style>
