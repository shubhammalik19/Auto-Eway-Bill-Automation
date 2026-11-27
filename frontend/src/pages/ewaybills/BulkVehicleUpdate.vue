<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import SummaryCard from '@/components/common/SummaryCard.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppEditableGrid from '@/components/tables/AppEditableGrid.vue'
import ConfirmDialog from '@/components/dialogs/ConfirmDialog.vue'
import OperationProgressDialog from '@/components/dialogs/OperationProgressDialog.vue'
import { VEHICLE_UPDATE_REASONS, TRANSPORT_MODES } from '@/constants/ewaybill'
import { fetchAutocompleteOptions } from '@/services/ewaybillService'
import { useEwayBillStore } from '@/stores/ewayBillStore'
import { createEmptyVehicleRow, useVehicleUpdateStore } from '@/stores/vehicleUpdateStore'
import { exportRowsToCsv } from '@/utils/formatters'
import { isValidEwbNumber, isValidVehicleNumber } from '@/utils/validators'

const store = useVehicleUpdateStore()
const ewbMasterStore = useEwayBillStore()

const showPreviewModal = ref(false)
const ewbOptions = ref([])
const vehicleOptions = ref([])
const placeOptions = ref([])
const selectedDbEwbs = ref([])

const quickFill = reactive({
  vehicle_number: '',
  place_of_change: '',
  reason_code: '',
})

onMounted(async () => {
  await Promise.all([store.loadHistory(), ewbMasterStore.loadList()])
  try {
    const auto = await fetchAutocompleteOptions()
    placeOptions.value = Array.isArray(auto?.places) ? auto.places : []
    vehicleOptions.value = Array.isArray(auto?.vehicles) ? auto.vehicles : []
    const autoEwbs = Array.isArray(auto?.eway_bills)
      ? auto.eway_bills.map((x) => ({
          value: x.ewb_number,
          label: x.doc_number ? `${x.ewb_number} (${x.doc_number})` : x.ewb_number,
        }))
      : []
    const masterMap = new Map(autoEwbs.map((o) => [o.value, o]))
    for (const m of ewbMasterStore.items || []) {
      if (m.ewb_number && !masterMap.has(m.ewb_number)) {
        masterMap.set(m.ewb_number, {
          value: m.ewb_number,
          label: m.doc_number ? `${m.ewb_number} (${m.doc_number})` : m.ewb_number,
        })
      }
    }
    ewbOptions.value = [...masterMap.values()]
  } catch {
    // Autocomplete optional
  }
})

function handleCreateVehicle(val) {
  const clean = String(val || '').toUpperCase().replace(/\s+/g, '')
  if (!clean) return
  if (!vehicleOptions.value.includes(clean)) vehicleOptions.value.push(clean)
  quickFill.vehicle_number = clean
}

function handleVehicleUpdate(val) {
  quickFill.vehicle_number = String(val || '').toUpperCase().replace(/\s+/g, '')
}

function handleCreatePlace(val) {
  const clean = String(val || '').trim()
  if (!clean) return
  if (!placeOptions.value.includes(clean)) placeOptions.value.push(clean)
  quickFill.place_of_change = clean
}

function addSelectedFromDb() {
  if (!selectedDbEwbs.value.length) return
  const existing = new Set(store.rows.map((r) => String(r.ewb_number || '').replace(/\D/g, '')).filter(Boolean))
  const nonEmpty = store.rows.filter((r) => String(r.ewb_number || '').trim())
  const masterByEwb = new Map((ewbMasterStore.items || []).map((m) => [m.ewb_number, m]))

  for (const ewb of selectedDbEwbs.value) {
    if (existing.has(ewb)) continue
    const master = masterByEwb.get(ewb)
    nonEmpty.push({
      ...createEmptyVehicleRow(),
      ewb_number: ewb,
      vehicle_number: quickFill.vehicle_number || master?.vehicle_number || '',
      place_of_change: quickFill.place_of_change || master?.from_place || '',
      reason_code: quickFill.reason_code || '',
    })
  }
  store.rows = [...nonEmpty, createEmptyVehicleRow()]
  selectedDbEwbs.value = []
}

function applyQuickFillToRows() {
  store.rows = store.rows.map((r) => {
    if (!String(r.ewb_number || '').trim()) return r
    return {
      ...r,
      vehicle_number: quickFill.vehicle_number || r.vehicle_number,
      place_of_change: quickFill.place_of_change || r.place_of_change,
      reason_code: quickFill.reason_code || r.reason_code,
    }
  })
}

const gridColumns = [
  { prop: 'ewb_number', name: 'EWB Number *', size: 150, pin: 'colPinStart', validate: isValidEwbNumber },
  { prop: 'transport_mode', name: 'Mode', size: 100, options: TRANSPORT_MODES },
  { prop: 'vehicle_number', name: 'Vehicle Number *', size: 145, validate: isValidVehicleNumber },
  { prop: 'place_of_change', name: 'Place of Change *', size: 150, validate: (v) => Boolean(String(v || '').trim()) },
  { prop: 'reason_code', name: 'Reason *', size: 150, options: VEHICLE_UPDATE_REASONS, validate: (v) => Boolean(String(v || '').trim()) },
  { prop: 'trans_doc_no', name: 'Trans Doc No', size: 130 },
  { prop: 'trans_doc_date', name: 'Trans Doc Date', size: 130 },
  { prop: 'execution_status', name: 'Status', size: 120, readonly: true },
  { prop: 'portal_response', name: 'Portal Response', size: 220, readonly: true },
]

const counts = computed(() => {
  const active = store.nonEmptyRows()
  const ok = active.filter((r) => r.execution_status === 'verified_success').length
  const failed = active.filter((r) => r.execution_status === 'failed' || r.execution_status === 'uncertain').length
  return { total: active.length, ok, failed, pending: active.length - ok - failed }
})

function handleImportedMatrix(matrix) {
  if (matrix.length < 2) return
  const imported = matrix.slice(1).map((cols) => ({
    ...createEmptyVehicleRow(),
    ewb_number: String(cols[0] || '').replace(/\D/g, ''),
    transport_mode: cols[1] || 'Road',
    vehicle_number: String(cols[2] || '').toUpperCase(),
    place_of_change: cols[3] || '',
    reason_code: cols[4] || '',
    trans_doc_no: cols[5] || '',
    trans_doc_date: cols[6] || '',
  }))
  store.rows = imported.filter((r) => r.ewb_number)
}

async function handlePreview() {
  const data = await store.runPreview()
  if (data) showPreviewModal.value = true
}

async function handleConfirmSubmit() {
  showPreviewModal.value = false
  await store.submitConfirmed()
}

function exportResults(mode = 'all') {
  const list = store.nonEmptyRows().filter((r) => {
    if (mode === 'success') return r.execution_status === 'verified_success'
    if (mode === 'failed') return r.execution_status === 'failed' || r.execution_status === 'uncertain'
    return true
  })
  exportRowsToCsv(
    `vehicle-updates-${mode}.csv`,
    ['EWB Number', 'Mode', 'Vehicle Number', 'Place of Change', 'Reason', 'Status', 'Portal Response'],
    list.map((r) => [r.ewb_number, r.transport_mode, r.vehicle_number, r.place_of_change, r.reason_code, r.execution_status, r.portal_response])
  )
}
</script>

<template>
  <div class="veh-page">
    <PageHeader title="Bulk Part-B Vehicle Update" subtitle="Independent row-level vehicle updates on Veh_upd.aspx with verification">
      <template #actions>
        <UButton label="Export Success" icon="i-lucide-download" size="sm" variant="outline" color="neutral" @click="exportResults('success')" />
        <UButton label="Export Failed" icon="i-lucide-download" size="sm" variant="outline" color="neutral" @click="exportResults('failed')" />
        <UButton label="Preview & Confirm" icon="i-lucide-check-circle" size="sm" :loading="store.submitting" @click="handlePreview" />
      </template>
    </PageHeader>

    <div class="stats-grid">
      <SummaryCard label="Active Rows" :value="counts.total" />
      <SummaryCard label="Verified Success" :value="counts.ok" tone="success" />
      <SummaryCard label="Failed / Uncertain" :value="counts.failed" tone="danger" />
      <SummaryCard label="Pending" :value="counts.pending" tone="info" />
    </div>

    <div class="app-card quick-fill-card">
      <div class="quick-fill-grid">
        <label class="qf-field">
          <span>Pick E-Way Bills from Database</span>
          <USelectMenu
            v-model="selectedDbEwbs"
            :items="ewbOptions"
            value-key="value"
            multiple
            size="sm"
            placeholder="Search &amp; select EWB(s)..."
          />
        </label>
        <label class="qf-field">
          <span>Vehicle Number *</span>
          <UInputMenu
            :model-value="quickFill.vehicle_number"
            :items="vehicleOptions"
            create-item
            size="sm"
            class="mono"
            placeholder="e.g. MH12AB1234"
            @update:model-value="handleVehicleUpdate"
            @create="handleCreateVehicle"
          />
        </label>
        <label class="qf-field">
          <span>Place of Change *</span>
          <UInputMenu
            v-model="quickFill.place_of_change"
            :items="placeOptions"
            create-item
            size="sm"
            placeholder="City / Place"
            @create="handleCreatePlace"
          />
        </label>
        <label class="qf-field">
          <span>Reason *</span>
          <USelect
            v-model="quickFill.reason_code"
            :items="VEHICLE_UPDATE_REASONS"
            value-key="value"
            size="sm"
            placeholder="Select Reason"
          />
        </label>
      </div>
      <div class="qf-actions">
        <UButton label="Add Selected EWBs" icon="i-lucide-plus" size="sm" :disabled="!selectedDbEwbs.length" @click="addSelectedFromDb" />
        <UButton label="Apply Vehicle/Place/Reason to Grid" icon="i-lucide-check" size="sm" variant="outline" color="neutral" :disabled="!counts.total" @click="applyQuickFillToRows" />
      </div>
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
      <AppEditableGrid
        v-model="store.rows"
        :columns="gridColumns"
        :create-empty-row="createEmptyVehicleRow"
        duplicate-key="ewb_number"
        :template-headers="['EWB Number', 'Mode', 'Vehicle Number', 'Place of Change', 'Reason Code', 'Trans Doc No', 'Trans Doc Date']"
        :template-sample="['302356142695', 'Road', 'MH12AB1234', 'Pune', '2', 'LR101', '27/11/2026']"
        template-filename="part-b-vehicle-template.csv"
        @import-rows="handleImportedMatrix"
      />
    </div>

    <ConfirmDialog
      :open="showPreviewModal && Boolean(store.previewData)"
      title="Confirm Bulk Part-B Vehicle Update"
      :confirm-label="`Submit Valid (${store.previewData?.valid_count || 0})`"
      :disabled="!store.previewData?.valid_count"
      :loading="store.submitting"
      @close="showPreviewModal = false"
      @confirm="handleConfirmSubmit"
    >
      <div v-if="store.previewData" class="preview-list">
        <p>Total: <strong>{{ store.previewData.total }}</strong> · Valid: <strong class="text-success">{{ store.previewData.valid_count }}</strong> · Invalid: <strong class="text-danger">{{ store.previewData.invalid_count }}</strong></p>
        <div v-for="r in store.previewData.rows" :key="r.row_index" class="preview-row">
          <span class="mono">{{ r.ewb_number }}</span>
          <span>{{ r.vehicle_number }} · {{ r.place_of_change }}</span>
          <StatusBadge :status="r.valid ? 'eligible' : 'ineligible'" :label="r.valid ? 'Valid' : r.error" />
        </div>
      </div>
    </ConfirmDialog>

    <OperationProgressDialog
      :open="store.submitting"
      title="Updating Part-B Vehicles"
      :message="store.liveEvent?.message || 'Processing vehicle updates sequentially...'"
      :completed="store.liveEvent?.completed || 0"
      :total="store.liveEvent?.total || counts.total"
      :cancellable="false"
    />
  </div>
</template>

<style scoped>
.veh-page {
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

.quick-fill-card {
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}

.quick-fill-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 0.65rem;
}

.qf-field {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-size: 0.78rem;
  font-weight: 600;
}

.qf-actions {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.preview-list {
  display: grid;
  gap: 0.45rem;
  max-height: 280px;
  overflow-y: auto;
  font-size: 0.83rem;
}

.preview-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  padding-bottom: 0.35rem;
  border-bottom: 1px solid var(--border-color);
}
</style>
