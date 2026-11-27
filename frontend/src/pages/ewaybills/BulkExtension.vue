<script setup>
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PageToolbar from '@/components/common/PageToolbar.vue'
import SummaryCard from '@/components/common/SummaryCard.vue'
import SearchInput from '@/components/common/SearchInput.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppDataTable from '@/components/tables/AppDataTable.vue'
import AppEditableGrid from '@/components/tables/AppEditableGrid.vue'
import ConfirmDialog from '@/components/dialogs/ConfirmDialog.vue'
import RecordDetailsDrawer from '@/components/dialogs/RecordDetailsDrawer.vue'
import OperationProgressDialog from '@/components/dialogs/OperationProgressDialog.vue'
import ExtensionSettingsModal from '@/components/ExtensionSettingsModal.vue'
import {
  CONSIGNMENT_STATUSES,
  EXTENSION_REASONS,
  EXTENSION_REASON_LABELS,
  TRANSPORT_MODES,
  VEHICLE_TYPES,
} from '@/constants/ewaybill'
import { useEwayBillStore } from '@/stores/ewayBillStore'
import { createEmptyExtensionRow, useExtensionStore } from '@/stores/extensionStore'
import { exportRowsToCsv, formatDateTime } from '@/utils/formatters'
import {
  isValidDistanceKm,
  isValidEwbNumber,
  isValidPincode,
  isValidVehicleNumber,
} from '@/utils/validators'

const ewbStore = useEwayBillStore()
const extStore = useExtensionStore()

const showSettingsModal = ref(false)
const showConfirmModal = ref(false)
const drawerRowIdx = ref(null)
const vehicleFilter = ref('')
const partyFilter = ref('')

onMounted(async () => {
  await Promise.all([ewbStore.loadList(), ewbStore.loadSummary(), extStore.loadHistory()])
})

const filteredMasterItems = computed(() => {
  const vf = vehicleFilter.value.trim().toLowerCase()
  const pf = partyFilter.value.trim().toLowerCase()
  return (ewbStore.items || []).filter((item) => {
    if (vf && !String(item.vehicle_number || '').toLowerCase().includes(vf)) return false
    if (pf && !`${item.from_gstin_info || ''} ${item.to_gstin_info || ''}`.toLowerCase().includes(pf)) return false
    return true
  })
})

const selectedMasterObjects = computed({
  get: () =>
    filteredMasterItems.value.filter((m) => extStore.selectedMasterEwbs.includes(m.ewb_number)),
  set: (rows) => {
    extStore.selectedMasterEwbs = (rows || []).map((r) => r.ewb_number)
  },
})

const step1Columns = [
  { field: 'ewb_number', header: 'EWB Number', mono: true, sortable: true },
  { field: 'doc_number', header: 'Doc No', sortable: true },
  { field: 'vehicle_number', header: 'Vehicle', mono: true },
  { field: 'to_gstin_info', header: 'Party', truncate: true },
  { field: 'valid_until', header: 'Valid Until', mono: true, sortable: true },
  { field: 'validity_status', header: 'Status' },
]

const validityOptions = [
  { label: 'All Validity', value: '__all__' },
  { label: 'Expiring Today', value: 'expiring_today' },
  { label: 'Past Validity', value: 'expired' },
]

async function handleFetchAndContinue() {
  const ok = await extStore.prepareFromEwbs(extStore.selectedMasterEwbs, ewbStore.items)
  if (ok) extStore.currentStep = 2
}

const gridColumns = [
  { prop: 'ewb_number', name: 'EWB Number *', size: 145, pin: 'colPinStart', validate: isValidEwbNumber },
  { prop: 'vehicle_number', name: 'Vehicle No *', size: 135, validate: isValidVehicleNumber },
  { prop: 'current_place', name: 'Current Place *', size: 150, validate: (v) => Boolean(String(v || '').trim()) },
  { prop: 'current_pincode', name: 'Current PIN *', size: 110, validate: isValidPincode },
  { prop: 'current_state', name: 'Current State *', size: 140, validate: (v) => Boolean(String(v || '').trim()) },
  { prop: 'destination_pincode', name: 'Dest PIN', size: 95, readonly: true },
  { prop: 'original_distance', name: 'Orig KM', size: 85, readonly: true },
  { prop: 'remaining_distance', name: 'Remaining KM *', size: 115, validate: isValidDistanceKm },
  { prop: 'reason_code', name: 'Reason *', size: 145, options: EXTENSION_REASONS, validate: (v) => Boolean(String(v || '').trim()) },
  { prop: 'remarks', name: 'Remarks *', size: 165, validate: (v) => Boolean(String(v || '').trim()) },
]

function isRowComplete(row) {
  return (
    isValidEwbNumber(row.ewb_number) &&
    isValidVehicleNumber(row.vehicle_number) &&
    Boolean(String(row.current_place || '').trim()) &&
    isValidPincode(row.current_pincode) &&
    Boolean(String(row.current_state || '').trim()) &&
    isValidDistanceKm(row.remaining_distance) &&
    Boolean(String(row.reason_code || '').trim()) &&
    Boolean(String(row.remarks || '').trim())
  )
}

const gridStats = computed(() => {
  const total = extStore.rows.length
  const ready = extStore.rows.filter(isRowComplete).length
  return { total, ready, incomplete: total - ready }
})

const drawerRow = computed(() =>
  drawerRowIdx.value !== null ? extStore.rows[drawerRowIdx.value] || null : null
)

function handleImportedMatrix(matrix) {
  if (matrix.length < 2) return
  const parsed = matrix.slice(1).map((cols) => ({
    ewb_number: cols[0] || '',
    vehicle_number: String(cols[1] || '').toUpperCase(),
    current_place: cols[2] || '',
    current_pincode: cols[3] || '',
    current_state: cols[4] || '',
    remaining_distance: cols[5] || '',
    reason_code: cols[6] || '99',
    remarks: cols[7] || 'Due to transit',
  }))
  extStore.importRows(parsed.filter((r) => r.ewb_number))
}

function handleApplySettings(settings) {
  extStore.applySettingsToRows(settings, settings.target_scope, settings.overwrite_edited)
}

async function handleValidateAndNext() {
  const summary = await extStore.runValidation()
  if (summary) extStore.currentStep = 3
}

const step3Columns = [
  { field: 'ewb_number', header: 'EWB Number', mono: true },
  { field: 'vehicle_number', header: 'Vehicle', mono: true },
  { field: 'current_place', header: 'Current Place' },
  { field: 'remaining_distance', header: 'Rem KM', mono: true },
  { field: 'reason_code', header: 'Reason' },
  { field: 'validation_status', header: 'Validation' },
  { field: 'operation_status', header: 'Op Status' },
  { field: 'new_validity', header: 'New Validity', mono: true },
  { field: 'portal_response', header: 'Portal Response', truncate: true },
]

const step3Counts = computed(() => {
  const selected = extStore.rows.filter((r) => r.selected && r.ewb_number)
  const eligible = extStore.validationSummary?.eligible_count ?? selected.filter(isRowComplete).length
  const ineligible = extStore.validationSummary?.ineligible_count ?? selected.length - eligible
  const success = selected.filter((r) => r.operation_status === 'verified_success').length
  const failed = selected.filter((r) => r.operation_status === 'failed' || r.operation_status === 'uncertain').length
  return { total: selected.length, eligible, ineligible, success, failed, pending: selected.length - success - failed }
})

async function handleConfirmExecute() {
  showConfirmModal.value = false
  await extStore.executeConfirmed()
}

function exportResults(mode = 'all') {
  const list = extStore.rows.filter((r) => {
    if (mode === 'success') return r.operation_status === 'verified_success'
    if (mode === 'failed') return r.operation_status === 'failed' || r.operation_status === 'uncertain'
    return Boolean(r.ewb_number)
  })
  exportRowsToCsv(
    `ewaybill-extensions-${mode}.csv`,
    ['EWB Number', 'Existing Validity', 'New Validity', 'Vehicle', 'Place', 'PIN', 'State', 'Rem KM', 'Reason', 'Remarks', 'Status', 'Portal Response'],
    list.map((r) => [r.ewb_number, r.existing_validity, r.new_validity, r.vehicle_number, r.current_place, r.current_pincode, r.current_state, r.remaining_distance, r.reason_code, r.remarks, r.operation_status, r.portal_response])
  )
}
</script>

<template>
  <div class="ext-wizard-page">
    <PageHeader title="Bulk E-Way Bill Extension" subtitle="Three-step workflow: Select & Fetch Print -> Prepare Grid -> Review & Execute">
      <template #actions>
        <div class="step-pills">
          <UButton label="1. Select" :variant="extStore.currentStep === 1 ? 'solid' : 'outline'" :color="extStore.currentStep === 1 ? 'primary' : 'neutral'" size="sm" @click="extStore.currentStep = 1" />
          <UButton label="2. Prepare" :variant="extStore.currentStep === 2 ? 'solid' : 'outline'" :color="extStore.currentStep === 2 ? 'primary' : 'neutral'" size="sm" @click="extStore.currentStep = 2" />
          <UButton label="3. Review & Submit" :variant="extStore.currentStep === 3 ? 'solid' : 'outline'" :color="extStore.currentStep === 3 ? 'primary' : 'neutral'" size="sm" @click="extStore.currentStep = 3" />
        </div>
      </template>
    </PageHeader>

    <UAlert
      v-if="extStore.notification"
      :color="extStore.notification.type === 'success' ? 'success' : 'error'"
      variant="subtle"
      :description="extStore.notification.message"
      close
      @update:open="!$event && extStore.clearNotification()"
    />

    <!-- STEP 1 -->
    <section v-if="extStore.currentStep === 1" class="step-section">
      <div class="stats-grid">
        <SummaryCard label="Total Master" :value="ewbStore.summary.total_records" />
        <SummaryCard label="Expiring Today" :value="ewbStore.summary.expiring_today" tone="warn" />
        <SummaryCard label="Past Validity" :value="ewbStore.summary.past_validity" tone="danger" />
        <SummaryCard label="Selected" :value="extStore.selectedMasterEwbs.length" tone="primary" />
      </div>

      <div class="app-card">
        <PageToolbar>
          <template #left>
            <SearchInput v-model="ewbStore.filters.q" placeholder="Search EWB / Doc..." @search="ewbStore.loadList()" />
            <input v-model="vehicleFilter" type="search" class="app-control" placeholder="Filter vehicle..." />
            <input v-model="partyFilter" type="search" class="app-control" placeholder="Filter party..." />
            <USelect
              :model-value="ewbStore.filters.validity_status || '__all__'"
              :items="validityOptions"
              value-key="value"
              size="sm"
              @update:model-value="ewbStore.filters.validity_status = $event === '__all__' ? '' : $event; ewbStore.loadList()"
            />
            <input v-model="ewbStore.filters.valid_date" type="date" class="app-control" @change="ewbStore.loadList()" />
          </template>
          <template #right>
            <UButton label="Sync from Portal" icon="i-lucide-refresh-cw" size="sm" variant="outline" color="neutral" :loading="ewbStore.syncing" @click="ewbStore.runSync()" />
          </template>
        </PageToolbar>

        <AppDataTable
          v-model:selection="selectedMasterObjects"
          :value="filteredMasterItems"
          :columns="step1Columns"
          :loading="ewbStore.loading"
          selectable
          data-key="ewb_number"
          :show-export="false"
        >
          <template #cell-valid_until="{ value }">
            <span class="mono">{{ formatDateTime(value) }}</span>
          </template>
          <template #cell-validity_status="{ value }">
            <StatusBadge :status="value || 'active'" />
          </template>
        </AppDataTable>
      </div>

      <footer class="sticky-footer">
        <span class="text-muted"><strong>{{ extStore.selectedMasterEwbs.length }}</strong> E-Way Bill(s) selected</span>
        <div class="footer-btns">
          <UButton v-if="extStore.rows.length" label="Open Grid" variant="outline" color="neutral" size="sm" @click="extStore.currentStep = 2" />
          <UButton label="Fetch Details & Continue" trailing-icon="i-lucide-arrow-right" size="sm" :loading="extStore.preparing" :disabled="!extStore.selectedMasterEwbs.length" @click="handleFetchAndContinue" />
        </div>
      </footer>
    </section>

    <!-- STEP 2 -->
    <section v-if="extStore.currentStep === 2" class="step-section">
      <div class="app-card">
        <PageToolbar>
          <template #left>
            <StatusBadge status="ready" :label="`Ready: ${gridStats.ready}`" />
            <StatusBadge v-if="gridStats.incomplete > 0" status="incomplete" :label="`Incomplete: ${gridStats.incomplete}`" />
          </template>
          <template #right>
            <UButton label="Common Settings" icon="i-lucide-sliders-horizontal" size="sm" variant="outline" color="neutral" @click="showSettingsModal = true" />
            <UButton v-if="extStore.rows.length" label="Edit Row 1 Details" icon="i-lucide-list" size="sm" variant="outline" color="neutral" @click="drawerRowIdx = 0" />
          </template>
        </PageToolbar>

        <AppEditableGrid
          v-model="extStore.rows"
          :columns="gridColumns"
          :create-empty-row="createEmptyExtensionRow"
          duplicate-key="ewb_number"
          :template-headers="['EWB Number', 'Vehicle Number', 'Current Place', 'Current Pincode', 'Current State', 'Remaining KM', 'Reason Code', 'Remarks']"
          :template-sample="['302356142695', 'MH12AB1234', 'Pune', '411001', 'MAHARASHTRA', '150', '99', 'Due to transit']"
          template-filename="ewaybill-extension-template.csv"
          @import-rows="handleImportedMatrix"
        />

        <div v-if="extStore.rows.length" class="drawer-strip">
          <span class="text-muted">Advanced fields drawer:</span>
          <UButton
            v-for="(r, i) in extStore.rows.slice(0, 8)"
            :key="i"
            :label="r.ewb_number || `Row ${i + 1}`"
            size="xs"
            variant="ghost"
            @click="drawerRowIdx = i"
          />
        </div>
      </div>

      <footer class="sticky-footer">
        <UButton label="Back to Select" icon="i-lucide-arrow-left" variant="outline" color="neutral" size="sm" @click="extStore.currentStep = 1" />
        <div class="footer-btns">
          <UButton label="Validate & Review" trailing-icon="i-lucide-arrow-right" size="sm" :disabled="!extStore.rows.length" @click="handleValidateAndNext" />
        </div>
      </footer>
    </section>

    <!-- STEP 3 -->
    <section v-if="extStore.currentStep === 3" class="step-section">
      <div class="stats-grid stats-grid-6">
        <SummaryCard label="Selected" :value="step3Counts.total" />
        <SummaryCard label="Eligible" :value="step3Counts.eligible" tone="success" />
        <SummaryCard label="Ineligible" :value="step3Counts.ineligible" tone="danger" />
        <SummaryCard label="Success" :value="step3Counts.success" tone="success" />
        <SummaryCard label="Failed" :value="step3Counts.failed" tone="danger" />
        <SummaryCard label="Pending" :value="step3Counts.pending" tone="info" />
      </div>

      <div class="app-card">
        <PageToolbar>
          <template #left>
            <strong>Review &amp; Execution Results</strong>
          </template>
          <template #right>
            <UButton label="Export All" icon="i-lucide-download" size="sm" variant="outline" color="neutral" @click="exportResults('all')" />
            <UButton label="Export Success" icon="i-lucide-download" size="sm" variant="outline" color="neutral" @click="exportResults('success')" />
            <UButton label="Export Failed" icon="i-lucide-download" size="sm" variant="outline" color="neutral" @click="exportResults('failed')" />
          </template>
        </PageToolbar>

        <AppDataTable
          :value="extStore.rows.filter((x) => x.selected && x.ewb_number)"
          :columns="step3Columns"
          :show-export="false"
        >
          <template #cell-reason_code="{ value }">
            <span>{{ EXTENSION_REASON_LABELS[value] || value || '-' }}</span>
          </template>
          <template #cell-validation_status="{ value }">
            <StatusBadge :status="value === 'Eligible' ? 'eligible' : 'ineligible'" :label="value" />
          </template>
          <template #cell-operation_status="{ value }">
            <StatusBadge :status="value" />
          </template>
        </AppDataTable>
      </div>

      <footer class="sticky-footer">
        <UButton label="Back to Prepare" icon="i-lucide-arrow-left" variant="outline" color="neutral" size="sm" :disabled="extStore.executing" @click="extStore.currentStep = 2" />
        <div class="footer-btns">
          <UButton v-if="extStore.executing" label="Cancel Job" color="error" size="sm" @click="extStore.cancelActiveJob()" />
          <UButton label="Start Extension" icon="i-lucide-play" size="sm" :loading="extStore.executing" :disabled="step3Counts.eligible === 0" @click="showConfirmModal = true" />
        </div>
      </footer>
    </section>

    <RecordDetailsDrawer :open="Boolean(drawerRow)" title="Advanced Extension Fields" @close="drawerRowIdx = null">
      <div v-if="drawerRow" class="drawer-form">
        <div><strong>EWB:</strong> <span class="mono">{{ drawerRow.ewb_number }}</span></div>
        <div><strong>Existing Validity:</strong> <span class="mono">{{ drawerRow.existing_validity || '-' }}</span></div>
        <div><strong>Source PIN:</strong> <span class="mono">{{ drawerRow.source_pincode || '-' }}</span></div>
        <div><strong>Dest PIN:</strong> <span class="mono">{{ drawerRow.destination_pincode || '-' }}</span></div>
        <label class="d-field"><span>Consignment Status</span><USelect v-model="drawerRow.consignment_status" :items="CONSIGNMENT_STATUSES" value-key="value" size="sm" /></label>
        <label class="d-field"><span>Transport Mode</span><USelect v-model="drawerRow.transport_mode" :items="TRANSPORT_MODES" value-key="value" size="sm" /></label>
        <label class="d-field"><span>Vehicle Type</span><USelect v-model="drawerRow.vehicle_type" :items="VEHICLE_TYPES" value-key="value" size="sm" /></label>
        <label class="d-field"><span>Trans Doc No</span><input v-model="drawerRow.trans_doc_no" type="text" class="app-control" /></label>
        <label class="d-field"><span>Trans Doc Date</span><input v-model="drawerRow.trans_doc_date" type="text" class="app-control" placeholder="DD/MM/YYYY" /></label>
      </div>
    </RecordDetailsDrawer>

    <ExtensionSettingsModal :open="showSettingsModal" @close="showSettingsModal = false" @apply="handleApplySettings" />

    <ConfirmDialog
      :open="showConfirmModal"
      title="Confirm Bulk E-Way Bill Extension"
      :confirm-label="`Start Extension (${step3Counts.eligible})`"
      :disabled="step3Counts.eligible === 0"
      :loading="extStore.executing"
      @close="showConfirmModal = false"
      @confirm="handleConfirmExecute"
    >
      <p>Selected: <strong>{{ step3Counts.total }}</strong> · Eligible: <strong class="text-success">{{ step3Counts.eligible }}</strong> · Ineligible: <strong class="text-danger">{{ step3Counts.ineligible }}</strong></p>
    </ConfirmDialog>

    <OperationProgressDialog
      :open="extStore.executing"
      title="Extending E-Way Bills"
      :message="extStore.liveEvent?.message || 'Processing extensions sequentially...'"
      :completed="extStore.liveEvent?.completed || 0"
      :total="extStore.liveEvent?.total || step3Counts.eligible"
      @cancel="extStore.cancelActiveJob()"
    />
  </div>
</template>

<style scoped>
.ext-wizard-page,
.step-section {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
  min-width: 0;
}

.step-pills { display: flex; gap: 0.4rem; flex-wrap: wrap; }

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 0.75rem;
}

.stats-grid-6 {
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
}

.sticky-footer {
  position: sticky;
  bottom: 0;
  z-index: 15;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 0.65rem 1rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.footer-btns { display: flex; gap: 0.5rem; }

.drawer-strip {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  flex-wrap: wrap;
  margin-top: 0.65rem;
}

.drawer-form { display: grid; gap: 0.75rem; font-size: 0.84rem; }

.d-field {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-weight: 600;
}
</style>
