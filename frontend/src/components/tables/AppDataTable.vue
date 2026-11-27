<script setup>
import { computed, ref } from 'vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import ColumnSelector from '@/components/tables/ColumnSelector.vue'
import { exportRowsToCsv } from '@/utils/formatters'

const props = defineProps({
  value: { type: Array, default: () => [] },
  columns: { type: Array, required: true },
  loading: { type: Boolean, default: false },
  selection: { type: Array, default: () => [] },
  selectable: { type: Boolean, default: false },
  dataKey: { type: String, default: 'id' },
  lazy: { type: Boolean, default: false },
  paginator: { type: Boolean, default: true },
  rows: { type: Number, default: 20 },
  totalRecords: { type: Number, default: 0 },
  first: { type: Number, default: 0 },
  scrollHeight: { type: String, default: 'calc(100vh - 340px)' },
  exportFilename: { type: String, default: 'export.csv' },
  showColumnSelector: { type: Boolean, default: true },
  showExport: { type: Boolean, default: true },
})

const emit = defineEmits(['update:selection', 'page', 'sort'])

const hiddenFields = ref([])
const sortField = ref('')
const sortOrder = ref(1)

const visibleColumns = computed(() =>
  props.columns.filter((c) => !hiddenFields.value.includes(c.field))
)

const currentPage = computed(() => Math.floor((props.first || 0) / (props.rows || 20)) + 1)

const displayedRows = computed(() => {
  let list = [...(props.value || [])]
  if (!props.lazy && sortField.value) {
    const f = sortField.value
    const dir = sortOrder.value
    list.sort((a, b) => String(a?.[f] ?? '').localeCompare(String(b?.[f] ?? '')) * dir)
  }
  if (!props.lazy && props.paginator && list.length > props.rows) {
    const start = (currentPage.value - 1) * props.rows
    list = list.slice(start, start + props.rows)
  }
  return list
})

const selectedKeys = computed(() => new Set((props.selection || []).map((r) => r?.[props.dataKey])))

const allPageSelected = computed(
  () =>
    displayedRows.value.length > 0 &&
    displayedRows.value.every((r) => selectedKeys.value.has(r?.[props.dataKey]))
)

function toggleSelectAll(checked) {
  if (checked) {
    const map = new Map((props.selection || []).map((r) => [r?.[props.dataKey], r]))
    for (const r of displayedRows.value) {
      map.set(r?.[props.dataKey], r)
    }
    emit('update:selection', [...map.values()])
  } else {
    const pageKeys = new Set(displayedRows.value.map((r) => r?.[props.dataKey]))
    emit(
      'update:selection',
      (props.selection || []).filter((r) => !pageKeys.has(r?.[props.dataKey]))
    )
  }
}

function toggleRow(row, checked) {
  const key = row?.[props.dataKey]
  const current = [...(props.selection || [])]
  if (checked) {
    if (!current.some((r) => r?.[props.dataKey] === key)) current.push(row)
  } else {
    const idx = current.findIndex((r) => r?.[props.dataKey] === key)
    if (idx >= 0) current.splice(idx, 1)
  }
  emit('update:selection', current)
}

function toggleSort(col) {
  if (!col.sortable) return
  if (sortField.value === col.field) {
    sortOrder.value = sortOrder.value === 1 ? -1 : 1
  } else {
    sortField.value = col.field
    sortOrder.value = 1
  }
  emit('sort', { sortField: sortField.value, sortOrder: sortOrder.value })
}

function handlePageChange(nextPage) {
  emit('page', { page: nextPage - 1, rows: props.rows })
}

function handleExport() {
  const cols = visibleColumns.value
  const headers = cols.map((c) => c.header)
  const rows = (props.value || []).map((row) => cols.map((c) => row[c.field] ?? ''))
  exportRowsToCsv(props.exportFilename, headers, rows)
}
</script>

<template>
  <div class="app-data-table-wrap">
    <div v-if="showColumnSelector || showExport || $slots.toolbar" class="dt-top-bar">
      <div class="dt-top-left">
        <slot name="toolbar" />
      </div>
      <div class="dt-top-right">
        <ColumnSelector v-if="showColumnSelector" v-model="hiddenFields" :columns="columns" />
        <UButton
          v-if="showExport"
          label="Export CSV"
          icon="i-lucide-download"
          size="sm"
          variant="outline"
          color="neutral"
          :disabled="!value.length"
          @click="handleExport"
        />
      </div>
    </div>

    <LoadingState v-if="loading && !value.length" :rows="6" />

    <div v-else class="table-container" :style="{ maxHeight: scrollHeight }">
      <table class="nu-table">
        <thead>
          <tr>
            <th v-if="selectable" class="col-chk">
              <UCheckbox :model-value="allPageSelected" @update:model-value="toggleSelectAll" />
            </th>
            <th
              v-for="col in visibleColumns"
              :key="col.field"
              :class="{ sortable: col.sortable }"
              @click="toggleSort(col)"
            >
              <span class="th-inner">
                <span>{{ col.header }}</span>
                <UIcon
                  v-if="col.sortable"
                  :name="
                    sortField === col.field
                      ? sortOrder === 1
                        ? 'i-lucide-arrow-up'
                        : 'i-lucide-arrow-down'
                      : 'i-lucide-chevrons-up-down'
                  "
                  class="sort-ico"
                />
              </span>
            </th>
            <th v-if="$slots.actions" class="col-actions">Actions</th>
          </tr>
        </thead>
        <tbody v-if="displayedRows.length === 0">
          <tr>
            <td :colspan="visibleColumns.length + (selectable ? 1 : 0) + ($slots.actions ? 1 : 0)">
              <EmptyState />
            </td>
          </tr>
        </tbody>
        <tbody v-else>
          <tr v-for="(row, idx) in displayedRows" :key="row[dataKey] ?? idx">
            <td v-if="selectable" class="col-chk">
              <UCheckbox
                :model-value="selectedKeys.has(row[dataKey])"
                @update:model-value="toggleRow(row, $event)"
              />
            </td>
            <td v-for="col in visibleColumns" :key="col.field">
              <slot :name="`cell-${col.field}`" :data="row" :value="row[col.field]">
                <span
                  :class="[col.mono ? 'mono' : '', col.truncate ? 'truncate cell-truncate' : '']"
                  :title="col.truncate ? String(row[col.field] ?? '') : undefined"
                >
                  {{ row[col.field] ?? '-' }}
                </span>
              </slot>
            </td>
            <td v-if="$slots.actions" class="col-actions">
              <slot name="actions" :data="row" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="paginator && (lazy ? totalRecords : value.length) > rows" class="dt-pager">
      <UPagination
        :page="currentPage"
        :items-per-page="rows"
        :total="lazy ? totalRecords : value.length"
        size="sm"
        @update:page="handlePageChange"
      />
    </div>
  </div>
</template>

<style scoped>
.app-data-table-wrap {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  min-width: 0;
  width: 100%;
}

.dt-top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.dt-top-left,
.dt-top-right {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.table-container {
  overflow: auto;
}

.nu-table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  font-size: 0.81rem;
}

.nu-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--bg-subtle);
  color: var(--text-secondary);
  font-weight: 600;
  font-size: 0.76rem;
  text-align: left;
  padding: 0.5rem 0.6rem;
  border-bottom: 1px solid var(--border-color);
  white-space: nowrap;
}

.nu-table thead th.sortable {
  cursor: pointer;
}

.th-inner {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}

.sort-ico {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.nu-table tbody td {
  padding: 0.42rem 0.6rem;
  border-bottom: 1px solid var(--border-color);
  white-space: nowrap;
  color: var(--text-primary);
}

.nu-table tbody tr:hover td {
  background: var(--bg-subtle);
}

.col-chk {
  width: 40px;
  text-align: center !important;
}

.col-actions {
  text-align: right !important;
}

.cell-truncate {
  display: inline-block;
  max-width: 240px;
  vertical-align: bottom;
}

.dt-pager {
  display: flex;
  justify-content: flex-end;
  padding-top: 0.25rem;
}
</style>
