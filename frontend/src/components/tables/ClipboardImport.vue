<script setup>
import { ref } from 'vue'

defineProps({
  open: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'imported'])
const text = ref('')

function handleImport() {
  const lines = text.value
    .replace(/\r\n/g, '\n')
    .split('\n')
    .map((l) => l.trim())
    .filter(Boolean)
  if (!lines.length) return
  const matrix = lines.map((line) => line.split(/\t|,/))
  emit('imported', matrix)
  text.value = ''
  emit('close')
}
</script>

<template>
  <UModal :open="open" title="Paste from Excel / CSV" @update:open="!$event && emit('close')">
    <template #body>
      <div class="clip-body">
        <p class="text-muted">Paste tab-separated or comma-separated rows copied from Excel.</p>
        <UTextarea v-model="text" :rows="8" class="w-full mono" placeholder="EWB Number&#9;Vehicle&#9;Place..." />
      </div>
    </template>
    <template #footer>
      <div class="flex justify-end gap-2 w-full">
        <UButton label="Cancel" variant="outline" color="neutral" size="sm" @click="emit('close')" />
        <UButton label="Import Rows" icon="i-lucide-check" size="sm" :disabled="!text.trim()" @click="handleImport" />
      </div>
    </template>
  </UModal>
</template>

<style scoped>
.clip-body {
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}
</style>
