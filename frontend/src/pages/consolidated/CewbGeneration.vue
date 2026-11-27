<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AppEditableGrid from '@/components/tables/AppEditableGrid.vue'
import ConfirmDialog from '@/components/dialogs/ConfirmDialog.vue'
import OperationProgressDialog from '@/components/dialogs/OperationProgressDialog.vue'
import TransportModeSelect from '@/components/business/TransportModeSelect.vue'
import { TRANSPORT_MODES } from '@/constants/ewaybill'
import { fetchAutocompleteOptions } from '@/services/ewaybillService'
import { createEmptyCewbRow, useCewbGenerationStore } from '@/stores/cewbGenerationStore'
import { useEwayBillStore } from '@/stores/ewayBillStore'
import { isValidEwbNumber, isValidVehicleNumber } from '@/utils/validators'

const store = useCewbGenerationStore()
const ewbMasterStore = useEwayBillStore()

const activeTab = ref('single')
const showPreviewModal = ref(false)
const placeOptions = ref([])
const vehicleOptions = ref([])
const ewbOptions = ref([])
const selectedDbEwbs = ref([])

const singleForm = reactive({
  transport_mode: 'Road',
  from_state: '',
  from_place: '',
  vehicle_number: '',
  ewb_raw: '',
})

onMounted(async () => {
  await Promise.all([store.loadStates(), store.loadHistory(), ewbMasterStore.loadList()])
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

function handleCreatePlace(val) {
  const clean = String(val || '').trim()
  if (!clean) return
  if (!placeOptions.value.includes(clean)) placeOptions.value.push(clean)
  singleForm.from_place = clean
}

function handleCreateVehicle(val) {
  const clean = String(val || '').toUpperCase().replace(/\s+/g, '')
  if (!clean) return
  if (!vehicleOptions.value.includes(clean)) vehicleOptions.value.push(clean)
  singleForm.vehicle_number = clean
}

function handleVehicleUpdate(val) {
  singleForm.vehicle_number = String(val || '').toUpperCase().replace(/\s+/g, '')
}

function handleSelectDbEwbs(selected) {
  const picked = Array.isArray(selected) ? selected : []
  selectedDbEwbs.value = picked
  const existing = singleEwbNumbers.value
  const merged = [...new Set([...existing, ...picked])]
  singleForm.ewb_raw = merged.join('\n')
}

const stateList = computed(() => (Array.isArray(store.states) ? store.states : []))

const stateOptions = computed(() =>
  stateList.value.map((s) => ({ label: s.name, value: s.value }))
)

const singleEwbNumbers = computed(() => [
  ...new Set(
    singleForm.ewb_raw
      .split(/[\s,;]+/)
      .map((s) => s.replace(/\D/g, ''))
      .filter(Boolean)
  ),
])

const gridColumns = computed(() => [
  { prop: 'group_id', name: 'Group ID *', size: 100, pin: 'colPinStart', validate: (v) => Boolean(String(v || '').trim()) },
  { prop: 'transport_mode', name: 'Mode', size: 100, options: TRANSPORT_MODES },
  { prop: 'from_state', name: 'From State *', size: 150, options: stateList.value.map((s) => s.name) },
  { prop: 'from_place', name: 'From Place *', size: 140, validate: (v) => Boolean(String(v || '').trim()) },
  { prop: 'vehicle_number', name: 'Vehicle Number *', size: 145, validate: isValidVehicleNumber },
  { prop: 'ewb_number', name: 'EWB Number *', size: 150, validate: isValidEwbNumber },
  { prop: 'validation_status', name: 'Validation Status', size: 130, readonly: true },
  { prop: 'generated_cewb_number', name: 'Generated CEWB', size: 145, readonly: true },
  { prop: 'portal_response', name: 'Portal Response', size: 220, readonly: true },
])

function handleImportedMatrix(matrix) {
  if (matrix.length < 2) return
  const imported = matrix.slice(1).map((cols) => ({
    ...createEmptyCewbRow(cols[0] || 'G1'),
    transport_mode: cols[1] || 'Road',
    from_state: cols[2] || '',
    from_place: cols[3] || '',
    vehicle_number: String(cols[4] || '').toUpperCase(),
    ewb_number: String(cols[5] || '').replace(/\D/g, ''),
  }))
  store.bulkRows = imported.filter((r) => r.ewb_number)
}

async function handlePreviewSingle() {
  const data = await store.runPreview([
    {
      group_id: 'SINGLE',
      transport_mode: singleForm.transport_mode,
      from_state: singleForm.from_state,
      from_place: singleForm.from_place,
      vehicle_number: singleForm.vehicle_number,
      ewb_numbers: singleEwbNumbers.value,
    },
  ])
  if (data) showPreviewModal.value = true
}

async function handlePreviewBulk() {
  const groupsMap = new Map()
  for (const r of store.bulkRows) {
    if (!r.ewb_number) continue
    const gid = r.group_id || 'G1'
    if (!groupsMap.has(gid)) {
      groupsMap.set(gid, {
        group_id: gid,
        transport_mode: r.transport_mode || 'Road',
        from_state: r.from_state || '',
        from_place: r.from_place || '',
        vehicle_number: r.vehicle_number || '',
        ewb_numbers: [],
      })
    }
    groupsMap.get(gid).ewb_numbers.push(r.ewb_number)
  }
  const data = await store.runPreview([...groupsMap.values()])
  if (data) showPreviewModal.value = true
}

async function handleConfirmGenerate() {
  showPreviewModal.value = false
  if (activeTab.value === 'single') {
    await store.submitSingle({
      transport_mode: singleForm.transport_mode,
      from_state: singleForm.from_state,
      from_place: singleForm.from_place,
      vehicle_number: singleForm.vehicle_number,
      ewb_numbers: singleEwbNumbers.value,
    })
  } else {
    await store.submitBulk(store.preview?.groups || [])
  }
}
</script>

<template>
  <div class="cewb-gen-page">
    <PageHeader title="Generate Consolidated E-Way Bill" subtitle="Single and grouped bulk generation on TripSheetGeneration.aspx">
      <template #actions>
        <UButton label="Single Generation" :variant="activeTab === 'single' ? 'solid' : 'outline'" :color="activeTab === 'single' ? 'primary' : 'neutral'" size="sm" @click="activeTab = 'single'" />
        <UButton label="Bulk Grid Generation" :variant="activeTab === 'bulk' ? 'solid' : 'outline'" :color="activeTab === 'bulk' ? 'primary' : 'neutral'" size="sm" @click="activeTab = 'bulk'" />
      </template>
    </PageHeader>

    <UAlert
      v-if="store.notification"
      :color="store.notification.type === 'success' ? 'success' : 'error'"
      variant="subtle"
      :description="store.notification.message"
      close
      @update:open="!$event && store.clearNotification()"
    />

    <!-- Single CEWB Tab -->
    <div v-if="activeTab === 'single'" class="app-card single-card">
      <div class="form-grid">
        <label class="field">
          <span>Transport Mode</span>
          <TransportModeSelect v-model="singleForm.transport_mode" />
        </label>
        <label class="field">
          <span>From State *</span>
          <USelectMenu v-model="singleForm.from_state" :items="stateOptions" value-key="value" size="sm" placeholder="Select State" />
        </label>
        <label class="field">
          <span>From Place *</span>
          <UInputMenu
            v-model="singleForm.from_place"
            :items="placeOptions"
            create-item
            size="sm"
            placeholder="Dispatch city/place"
            @create="handleCreatePlace"
          />
        </label>
        <label class="field">
          <span>Vehicle Number *</span>
          <UInputMenu
            :model-value="singleForm.vehicle_number"
            :items="vehicleOptions"
            create-item
            size="sm"
            class="mono"
            placeholder="e.g. MH12AB1234"
            @update:model-value="handleVehicleUpdate"
            @create="handleCreateVehicle"
          />
        </label>
      </div>

      <label class="field">
        <span>Pick E-Way Bills from Database</span>
        <USelectMenu
          :model-value="selectedDbEwbs"
          :items="ewbOptions"
          value-key="value"
          multiple
          size="sm"
          placeholder="Search &amp; select E-Way Bills from database..."
          @update:model-value="handleSelectDbEwbs"
        />
      </label>

      <label class="field">
        <span>E-Way Bill Numbers ({{ singleEwbNumbers.length }} detected)</span>
        <UTextarea v-model="singleForm.ewb_raw" :rows="4" class="mono w-full" placeholder="Paste multiple EWB numbers..." />
      </label>

      <div class="single-actions">
        <UButton label="Fetch & Preview Generation" icon="i-lucide-search" size="sm" :loading="store.loading" :disabled="!singleEwbNumbers.length" @click="handlePreviewSingle" />
      </div>
    </div>

    <!-- Bulk CEWB Tab -->
    <div v-else class="app-card bulk-card">
      <AppEditableGrid
        v-model="store.bulkRows"
        :columns="gridColumns"
        :create-empty-row="() => createEmptyCewbRow('G1')"
        duplicate-key="ewb_number"
        :template-headers="['Group ID', 'Transport Mode', 'From State', 'From Place', 'Vehicle Number', 'EWB Number']"
        :template-sample="['G1', 'Road', 'MAHARASHTRA', 'Pune', 'MH12AB1234', '302356142695']"
        template-filename="cewb-bulk-template.csv"
        @import-rows="handleImportedMatrix"
      />
      <div class="single-actions">
        <UButton label="Preview & Generate Groups" icon="i-lucide-check-circle" size="sm" :loading="store.loading" @click="handlePreviewBulk" />
      </div>
    </div>

    <ConfirmDialog
      :open="showPreviewModal && Boolean(store.preview)"
      title="Confirm Consolidated E-Way Bill Generation"
      confirm-label="Confirm & Generate"
      :loading="store.generating"
      @close="showPreviewModal = false"
      @confirm="handleConfirmGenerate"
    >
      <div v-if="store.preview" class="preview-summary">
        <div v-for="(grp, idx) in store.preview.groups || [store.preview]" :key="idx" class="grp-item">
          <div><strong>Group {{ grp.group_id || 'Single' }}</strong> · <span class="mono">{{ grp.vehicle_number }}</span></div>
          <StatusBadge :status="grp.valid === false ? 'failed' : 'eligible'" :label="grp.valid === false ? grp.error : `${(grp.ewb_numbers || []).length} EWB(s)`" />
        </div>
      </div>
    </ConfirmDialog>

    <OperationProgressDialog
      :open="store.generating"
      title="Generating Consolidated E-Way Bills"
      :message="store.liveEvent?.message || 'Submitting TripSheetGeneration.aspx...'"
      :cancellable="false"
    />
  </div>
</template>

<style scoped>
.cewb-gen-page {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  min-width: 0;
}

.single-card,
.bulk-card {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 0.75rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  font-size: 0.8rem;
  font-weight: 600;
}

.w-full { width: 100%; }
.single-actions { display: flex; justify-content: flex-end; }

.preview-summary {
  display: grid;
  gap: 0.5rem;
  max-height: 260px;
  overflow-y: auto;
}

.grp-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 0.35rem;
  border-bottom: 1px solid var(--border-color);
  font-size: 0.84rem;
}
</style>
