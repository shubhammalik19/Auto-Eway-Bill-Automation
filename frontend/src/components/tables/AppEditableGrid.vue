<script setup>
import { computed, ref, watch } from 'vue'
import VGrid from '@revolist/vue3-datagrid'
import ExcelImportDialog from '@/components/tables/ExcelImportDialog.vue'
import ClipboardImport from '@/components/tables/ClipboardImport.vue'

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  columns: { type: Array, required: true },
  height: { type: String, default: '460px' },
  canAddRow: { type: Boolean, default: true },
  canDeleteRow: { type: Boolean, default: true },
  createEmptyRow: { type: Function, default: () => ({}) },
  duplicateKey: { type: String, default: '' },
  templateHeaders: { type: Array, default: () => [] },
  templateSample: { type: Array, default: () => [] },
  templateFilename: { type: String, default: 'template.csv' },
})

const emit = defineEmits(['update:modelValue', 'row-action', 'import-rows'])

const gridRef = ref(null)
const showExcelDialog = ref(false)
const showClipboardDialog = ref(false)
const lastFocusedCell = ref({ rowIndex: 0, prop: '' })
const selectedRange = ref(null)

const undoStack = ref([])
const redoStack = ref([])

function pushUndoSnapshot(rows) {
  undoStack.value.push(JSON.parse(JSON.stringify(rows || [])))
  if (undoStack.value.length > 30) undoStack.value.shift()
  redoStack.value = []
}

function undo() {
  if (!undoStack.value.length) return
  redoStack.value.push(JSON.parse(JSON.stringify(props.modelValue || [])))
  const prev = undoStack.value.pop()
  emit('update:modelValue', prev)
}

function redo() {
  if (!redoStack.value.length) return
  undoStack.value.push(JSON.parse(JSON.stringify(props.modelValue || [])))
  const next = redoStack.value.pop()
  emit('update:modelValue', next)
}

const duplicateValues = computed(() => {
  if (!props.duplicateKey) return new Set()
  const counts = new Map()
  for (const row of props.modelValue || []) {
    const val = String(row[props.duplicateKey] || '').trim()
    if (!val) continue
    counts.set(val, (counts.get(val) || 0) + 1)
  }
  return new Set([...counts.entries()].filter(([, c]) => c > 1).map(([v]) => v))
})

const revoColumns = computed(() =>
  props.columns.map((col) => ({
    prop: col.prop,
    name: col.name,
    size: col.size || 140,
    pin: col.pin,
    readonly: Boolean(col.readonly),
    columnType: col.columnType || (col.options ? 'select' : undefined),
    source: col.options ? col.options.map((o) => (typeof o === 'object' ? o.value : o)) : undefined,
    cellProperties: ({ model }) => {
      const classes = []
      if (col.validate && !col.validate(model[col.prop], model)) {
        classes.push('revo-cell-invalid')
      }
      if (
        props.duplicateKey &&
        col.prop === props.duplicateKey &&
        duplicateValues.value.has(String(model[col.prop] || '').trim())
      ) {
        classes.push('revo-cell-duplicate')
      }
      return classes.length ? { class: classes.join(' ') } : undefined
    },
  }))
)

const sourceRows = computed(() => props.modelValue || [])

function handleAfterEdit(e) {
  const detail = e.detail || e
  const next = JSON.parse(JSON.stringify(props.modelValue || []))
  pushUndoSnapshot(props.modelValue)
  if (detail?.models) {
    for (const [idxStr, model] of Object.entries(detail.models)) {
      const idx = Number(idxStr)
      if (next[idx]) next[idx] = { ...next[idx], ...model }
    }
  } else if (typeof detail?.rowIndex === 'number' && detail?.prop) {
    if (next[detail.rowIndex]) {
      next[detail.rowIndex] = { ...next[detail.rowIndex], [detail.prop]: detail.val }
    }
  }
  emit('update:modelValue', next)
}

function handleBeforeFocus(e) {
  const detail = e.detail || e
  if (detail?.prop) {
    lastFocusedCell.value = { rowIndex: detail.rowIndex ?? 0, prop: detail.prop }
  }
}

function handleSetRange(e) {
  selectedRange.value = e.detail || e
}

function addRow() {
  pushUndoSnapshot(props.modelValue)
  emit('update:modelValue', [...(props.modelValue || []), props.createEmptyRow()])
}

function deleteLastOrSelected() {
  const rows = [...(props.modelValue || [])]
  if (!rows.length) return
  pushUndoSnapshot(rows)
  const idx = lastFocusedCell.value.rowIndex
  if (idx >= 0 && idx < rows.length) {
    rows.splice(idx, 1)
  } else {
    rows.pop()
  }
  emit('update:modelValue', rows)
}

function copyToNextRow() {
  const { rowIndex, prop } = lastFocusedCell.value
  const rows = JSON.parse(JSON.stringify(props.modelValue || []))
  if (!prop || rowIndex < 0 || rowIndex >= rows.length - 1) return
  pushUndoSnapshot(props.modelValue)
  rows[rowIndex + 1][prop] = rows[rowIndex][prop]
  emit('update:modelValue', rows)
}

function copyDownAll() {
  const { rowIndex, prop } = lastFocusedCell.value
  const rows = JSON.parse(JSON.stringify(props.modelValue || []))
  if (!prop || rowIndex < 0 || rowIndex >= rows.length) return
  pushUndoSnapshot(props.modelValue)
  const val = rows[rowIndex][prop]
  for (let i = rowIndex + 1; i < rows.length; i += 1) {
    rows[i][prop] = val
  }
  emit('update:modelValue', rows)
}

function fillSelectedRange() {
  const range = selectedRange.value
  const rows = JSON.parse(JSON.stringify(props.modelValue || []))
  const { rowIndex, prop } = lastFocusedCell.value
  if (!prop || !rows[rowIndex]) return
  pushUndoSnapshot(props.modelValue)
  const val = rows[rowIndex][prop]
  const startY = range?.y ?? rowIndex
  const endY = range?.y1 ?? rowIndex
  for (let r = Math.min(startY, endY); r <= Math.max(startY, endY); r += 1) {
    if (rows[r]) rows[r][prop] = val
  }
  emit('update:modelValue', rows)
}

function downloadTemplate() {
  if (!props.templateHeaders.length) return
  const lines = [props.templateHeaders.join(',')]
  if (props.templateSample.length) lines.push(props.templateSample.join(','))
  const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = props.templateFilename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

watch(
  () => props.modelValue?.length,
  () => {
    if (lastFocusedCell.value.rowIndex >= (props.modelValue?.length || 0)) {
      lastFocusedCell.value.rowIndex = Math.max(0, (props.modelValue?.length || 1) - 1)
    }
  }
)
</script>

<template>
  <div class="editable-grid-shell">
    <div class="grid-toolbar">
      <div class="grid-tools-left">
        <UButton v-if="canAddRow" label="Add Row" icon="i-lucide-plus" size="sm" variant="outline" color="neutral" @click="addRow" />
        <UButton v-if="canDeleteRow" label="Delete Row" icon="i-lucide-trash-2" size="sm" variant="outline" color="neutral" :disabled="!sourceRows.length" @click="deleteLastOrSelected" />
        <UButton label="Copy Next" icon="i-lucide-arrow-down" size="sm" variant="outline" color="neutral" :disabled="!lastFocusedCell.prop" @click="copyToNextRow" />
        <UButton label="Copy Down All" icon="i-lucide-chevrons-down" size="sm" variant="outline" color="neutral" :disabled="!lastFocusedCell.prop" @click="copyDownAll" />
        <UButton label="Fill Selected" icon="i-lucide-copy" size="sm" variant="outline" color="neutral" :disabled="!lastFocusedCell.prop" @click="fillSelectedRange" />
        <UButton icon="i-lucide-undo-2" size="sm" variant="outline" color="neutral" :disabled="!undoStack.length" title="Undo" @click="undo" />
        <UButton icon="i-lucide-redo-2" size="sm" variant="outline" color="neutral" :disabled="!redoStack.length" title="Redo" @click="redo" />
      </div>

      <div class="grid-tools-right">
        <UButton v-if="templateHeaders.length" label="Template" icon="i-lucide-download" size="sm" variant="outline" color="neutral" @click="downloadTemplate" />
        <UButton label="Paste" icon="i-lucide-clipboard-paste" size="sm" variant="outline" color="neutral" @click="showClipboardDialog = true" />
        <UButton label="Import CSV/XLSX" icon="i-lucide-upload" size="sm" variant="outline" color="neutral" @click="showExcelDialog = true" />
        <slot name="extra-actions" />
      </div>
    </div>

    <div class="revogrid-wrap" :style="{ height }">
      <VGrid
        ref="gridRef"
        theme="compact"
        :source="sourceRows"
        :columns="revoColumns"
        :range="true"
        :use-clipboard="true"
        :resize="true"
        :row-size="34"
        @afteredit="handleAfterEdit"
        @beforecellfocus="handleBeforeFocus"
        @setrange="handleSetRange"
      />
    </div>

    <ExcelImportDialog
      :open="showExcelDialog"
      @close="showExcelDialog = false"
      @imported="emit('import-rows', $event)"
    />

    <ClipboardImport
      :open="showClipboardDialog"
      @close="showClipboardDialog = false"
      @imported="emit('import-rows', $event)"
    />
  </div>
</template>

<style scoped>
.editable-grid-shell {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  min-width: 0;
  width: 100%;
}

.grid-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.grid-tools-left,
.grid-tools-right {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  flex-wrap: wrap;
}

.revogrid-wrap {
  width: 100%;
  min-width: 0;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  overflow: hidden;
  background: var(--bg-surface);
}

:deep(.revo-cell-invalid) {
  background-color: #fef2f2 !important;
  box-shadow: inset 0 0 0 1px #dc2626;
}

:deep(.revo-cell-duplicate) {
  background-color: #fef3c7 !important;
  box-shadow: inset 0 0 0 1px #d97706;
}
</style>
