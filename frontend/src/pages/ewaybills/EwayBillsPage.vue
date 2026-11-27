<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppDataTable from '@/components/tables/AppDataTable.vue'
import RecordDetailsDrawer from '@/components/dialogs/RecordDetailsDrawer.vue'
import {
  bulkSearchEwayBills,
  downloadBulkEwayBillPdfs,
  downloadSingleEwayBillPdf,
} from '@/services/ewaybillService'
import { createWsConnection } from '@/services/websocket/wsManager'

const rawInput = ref('')
const loading = ref(false)
const bulkPdfLoading = ref(false)
const pdfLoadingEwb = ref(null)
const error = ref('')
const searchResponse = ref(null)
const activeRow = ref(null)
const progress = ref(null)
let wsConn = null

const detectedNumbers = computed(() => {
  const parts = rawInput.value
    .split(/[\s,;]+/)
    .map((s) => s.replace(/\D/g, ''))
    .filter(Boolean)
  return [...new Set(parts)]
})

const foundEwbNumbers = computed(() =>
  (searchResponse.value?.results || []).filter((r) => r.found).map((r) => r.ewb_no)
)

const columns = [
  { field: 'ewb_no', header: 'EWB Number', mono: true, sortable: true },
  { field: 'found', header: 'Status' },
  { field: 'document_no', header: 'Doc No', sortable: true },
  { field: 'valid_until', header: 'Valid Until', mono: true },
  { field: 'latest_vehicle', header: 'Vehicle', mono: true },
  { field: 'place_of_dispatch', header: 'Dispatch Place', truncate: true },
  { field: 'place_of_delivery', header: 'Delivery Place', truncate: true },
]

onBeforeUnmount(() => {
  if (wsConn) wsConn.close()
})

async function handleSearch() {
  error.value = ''
  if (!detectedNumbers.value.length) {
    error.value = 'Please paste at least one 12-digit E-Way Bill number.'
    return
  }
  loading.value = true
  progress.value = null
  wsConn = createWsConnection('/ws/bulk-search', {
    onMessage: (data) => {
      if (data.event === 'progress') progress.value = data
    },
  })
  try {
    searchResponse.value = await bulkSearchEwayBills(rawInput.value)
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
    if (wsConn) {
      wsConn.close()
      wsConn = null
    }
  }
}

async function handleDownloadPdf(ewbNo) {
  pdfLoadingEwb.value = ewbNo
  try {
    await downloadSingleEwayBillPdf(ewbNo)
  } catch (err) {
    error.value = err.message
  } finally {
    pdfLoadingEwb.value = null
  }
}

async function handleDownloadBulkPdf() {
  if (!foundEwbNumbers.value.length) return
  bulkPdfLoading.value = true
  try {
    await downloadBulkEwayBillPdfs(foundEwbNumbers.value)
  } catch (err) {
    error.value = err.message
  } finally {
    bulkPdfLoading.value = false
  }
}
</script>

<template>
  <div class="ewb-master-page">
    <PageHeader title="E-Way Bill Master & Bulk Search" subtitle="Fetch live Part-A, Part-B, vehicle history, and official PDFs from EBPrint.aspx">
      <template #actions>
        <UButton
          v-if="foundEwbNumbers.length"
          label="Download All PDFs"
          icon="i-lucide-file-text"
          size="sm"
          variant="outline"
          color="neutral"
          :loading="bulkPdfLoading"
          @click="handleDownloadBulkPdf"
        />
      </template>
    </PageHeader>

    <div class="app-card search-panel">
      <label class="field-label">Paste E-Way Bill Numbers (newline, comma, or space separated)</label>
      <UTextarea v-model="rawInput" :rows="3" class="mono w-full" placeholder="e.g. 302356142695, 342356142691" />
      <div class="search-actions">
        <span class="text-muted">{{ detectedNumbers.length }} unique EWB number(s) detected</span>
        <UButton label="Fetch Latest Details" icon="i-lucide-search" size="sm" :loading="loading" @click="handleSearch" />
      </div>
      <UProgress v-if="loading && progress" :model-value="progress.total ? Math.round((progress.completed / progress.total) * 100) : null" />
    </div>

    <UAlert v-if="error" color="error" variant="subtle" :description="error" close @update:open="!$event && (error = '')" />

    <div v-if="searchResponse" class="app-card">
      <AppDataTable
        :value="searchResponse.results || []"
        :columns="columns"
        :loading="loading"
        export-filename="ewaybill-search-results.csv"
      >
        <template #cell-found="{ value }">
          <StatusBadge :status="value ? 'active' : 'failed'" :label="value ? 'Found' : 'Not Found'" />
        </template>
        <template #actions="{ data }">
          <div class="row-btns">
            <UButton icon="i-lucide-eye" variant="ghost" color="neutral" size="xs" title="Part-A / Part-B & Vehicle History" @click="activeRow = data" />
            <UButton
              v-if="data.found"
              icon="i-lucide-file-text"
              variant="ghost"
              color="neutral"
              size="xs"
              :loading="pdfLoadingEwb === data.ewb_no"
              title="Download PDF"
              @click="handleDownloadPdf(data.ewb_no)"
            />
          </div>
        </template>
      </AppDataTable>
    </div>

    <RecordDetailsDrawer :open="Boolean(activeRow)" title="E-Way Bill Print Details" @close="activeRow = null">
      <div v-if="activeRow" class="print-drawer">
        <div class="meta-row"><span>EWB No</span><strong class="mono">{{ activeRow.ewb_no }}</strong></div>
        <div class="meta-row"><span>EWB Date</span><span>{{ activeRow.ewb_date || '-' }}</span></div>
        <div class="meta-row"><span>Valid Until</span><span class="mono">{{ activeRow.valid_until || '-' }}</span></div>
        <div class="meta-row"><span>Supplier</span><span>{{ activeRow.supplier_gstin || '-' }}</span></div>
        <div class="meta-row"><span>Dispatch</span><span>{{ activeRow.place_of_dispatch || '-' }}</span></div>
        <div class="meta-row"><span>Recipient</span><span>{{ activeRow.recipient_gstin || '-' }}</span></div>
        <div class="meta-row"><span>Delivery</span><span>{{ activeRow.place_of_delivery || '-' }}</span></div>
        <div class="meta-row"><span>Doc No / Date</span><span>{{ activeRow.document_no || '-' }} ({{ activeRow.document_date || '-' }})</span></div>
        <div class="meta-row"><span>Goods Value</span><span>{{ activeRow.value_of_goods || '-' }}</span></div>

        <h4 class="vh-title">Vehicle History</h4>
        <div v-if="!activeRow.vehicle_history?.length" class="text-muted">No vehicle history entries.</div>
        <div v-for="(vh, i) in activeRow.vehicle_history || []" :key="i" class="vh-item">
          <div><strong class="mono">{{ vh.vehicle_no }}</strong> ({{ vh.mode }})</div>
          <div class="text-muted">{{ vh.from_place }} · {{ vh.entered_date }}</div>
        </div>
      </div>
    </RecordDetailsDrawer>
  </div>
</template>

<style scoped>
.ewb-master-page {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  min-width: 0;
}

.search-panel {
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}

.field-label {
  font-size: 0.82rem;
  font-weight: 600;
}

.search-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.w-full { width: 100%; }

.row-btns {
  display: flex;
  justify-content: flex-end;
  gap: 0.25rem;
}

.print-drawer {
  display: grid;
  gap: 0.55rem;
  font-size: 0.83rem;
}

.meta-row {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  padding-bottom: 0.35rem;
  border-bottom: 1px solid var(--border-color);
}

.vh-title { margin-top: 0.5rem; font-size: 0.88rem; font-weight: 700; }

.vh-item {
  padding: 0.45rem;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background: var(--bg-subtle);
}
</style>
