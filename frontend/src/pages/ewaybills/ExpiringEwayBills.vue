<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import PageToolbar from '@/components/common/PageToolbar.vue'
import SummaryCard from '@/components/common/SummaryCard.vue'
import SearchInput from '@/components/common/SearchInput.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppDataTable from '@/components/tables/AppDataTable.vue'
import BulkActions from '@/components/tables/BulkActions.vue'
import RecordDetailsDrawer from '@/components/dialogs/RecordDetailsDrawer.vue'
import EwayBillDetails from '@/components/business/EwayBillDetails.vue'
import { useEwayBillStore } from '@/stores/ewayBillStore'
import { useExtensionStore } from '@/stores/extensionStore'
import { formatDateTime } from '@/utils/formatters'

const router = useRouter()
const store = useEwayBillStore()
const extStore = useExtensionStore()

const selectedRows = ref([])
const detailItem = ref(null)

onMounted(async () => {
  await Promise.all([store.loadSummary(), store.loadList(), store.loadSyncHistory()])
})

const validityOptions = [
  { label: 'All Validity', value: '__all__' },
  { label: 'Expiring Today', value: 'expiring_today' },
  { label: 'Past Validity', value: 'expired' },
  { label: 'Valid', value: 'valid' },
]

const columns = [
  { field: 'ewb_number', header: 'EWB Number', mono: true, sortable: true },
  { field: 'doc_number', header: 'Doc No', sortable: true },
  { field: 'vehicle_number', header: 'Vehicle', mono: true },
  { field: 'to_gstin_info', header: 'Party', truncate: true },
  { field: 'from_pincode', header: 'From PIN', mono: true },
  { field: 'to_pincode', header: 'To PIN', mono: true },
  { field: 'valid_until', header: 'Valid Until', mono: true, sortable: true },
  { field: 'validity_status', header: 'Status' },
]

function handlePage(event) {
  store.page = event.page + 1
  store.pageSize = event.rows
  store.loadList()
}

function handleSearch() {
  store.page = 1
  store.loadList()
}

async function openDetails(row) {
  detailItem.value = row
  try {
    detailItem.value = await store.loadDetail(row.id)
  } catch {
    // Keep row data
  }
}

async function sendToBulkExtension() {
  const ewbs = selectedRows.value.map((r) => r.ewb_number).filter(Boolean)
  if (!ewbs.length) return
  extStore.selectedMasterEwbs = ewbs
  extStore.currentStep = 1
  await router.push({ name: 'bulk-extension' })
}
</script>

<template>
  <div class="expiring-page">
    <PageHeader title="Expiring E-Way Bills" subtitle="Sync ConsReport_New.aspx records and launch bulk extensions">
      <template #actions>
        <UButton label="Sync from Portal" icon="i-lucide-refresh-cw" size="sm" :loading="store.syncing" @click="store.runSync()" />
      </template>
    </PageHeader>

    <div class="stats-grid">
      <SummaryCard label="Total Master" :value="store.summary.total_records" />
      <SummaryCard label="Expiring Today" :value="store.summary.expiring_today" tone="warn" />
      <SummaryCard label="Past Validity" :value="store.summary.past_validity" tone="danger" />
      <SummaryCard label="Last Sync" :value="formatDateTime(store.summary.last_successful_sync_at)" />
    </div>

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
          <SearchInput v-model="store.filters.q" placeholder="Search EWB, Doc, Party..." @search="handleSearch" />
          <USelect
            :model-value="store.filters.validity_status || '__all__'"
            :items="validityOptions"
            value-key="value"
            size="sm"
            @update:model-value="store.filters.validity_status = $event === '__all__' ? '' : $event; handleSearch()"
          />
          <input v-model="store.filters.valid_date" type="date" class="app-control" @change="handleSearch" />
        </template>
      </PageToolbar>

      <BulkActions :selected-count="selectedRows.length">
        <UButton label="Extend Selected" icon="i-lucide-calendar-plus" size="sm" @click="sendToBulkExtension" />
      </BulkActions>

      <AppDataTable
        v-model:selection="selectedRows"
        :value="store.items"
        :columns="columns"
        :loading="store.loading"
        selectable
        lazy
        :rows="store.pageSize"
        :total-records="store.total"
        :first="(store.page - 1) * store.pageSize"
        export-filename="expiring-ewaybills.csv"
        @page="handlePage"
      >
        <template #cell-valid_until="{ value }">
          <span class="mono">{{ formatDateTime(value) }}</span>
        </template>
        <template #cell-validity_status="{ value }">
          <StatusBadge :status="value || 'active'" />
        </template>
        <template #actions="{ data }">
          <UButton icon="i-lucide-eye" variant="ghost" color="neutral" size="xs" @click="openDetails(data)" />
        </template>
      </AppDataTable>
    </div>

    <RecordDetailsDrawer :open="Boolean(detailItem)" title="E-Way Bill Details" @close="detailItem = null">
      <EwayBillDetails :record="detailItem" />
    </RecordDetailsDrawer>
  </div>
</template>

<style scoped>
.expiring-page {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  min-width: 0;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 0.75rem;
}
</style>
