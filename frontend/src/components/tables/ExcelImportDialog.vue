<script setup>
import { ref } from 'vue'
import { parseSpreadsheetFile } from '@/utils/spreadsheet'

defineProps({
  open: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'imported'])
const error = ref('')

async function handleFileChange(event) {
  const file = event.target.files?.[0]
  if (!file) return
  event.target.value = ''
  error.value = ''
  try {
    const matrix = await parseSpreadsheetFile(file)
    if (!matrix.length) {
      error.value = 'Selected file contains no rows.'
      return
    }
    emit('imported', matrix)
    emit('close')
  } catch (err) {
    error.value = err.message || 'Failed to parse file.'
  }
}
</script>

<template>
  <UModal :open="open" title="Import CSV / Excel (.xlsx)" @update:open="!$event && emit('close')">
    <template #body>
      <div class="excel-body">
        <p class="text-muted">Select a `.csv` or `.xlsx` file. The first row will be treated as column headers.</p>
        <input type="file" accept=".csv,.xlsx" class="app-control" @change="handleFileChange" />
        <p v-if="error" class="text-danger">{{ error }}</p>
      </div>
    </template>
    <template #footer>
      <div class="flex justify-end w-full">
        <UButton label="Close" variant="outline" color="neutral" size="sm" @click="emit('close')" />
      </div>
    </template>
  </UModal>
</template>

<style scoped>
.excel-body {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
</style>
