<script setup>
defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: 'Portal Session Notice' },
  message: { type: String, default: 'Your GST E-Way Bill portal session has expired. Please re-authenticate to continue.' },
})

const emit = defineEmits(['close', 'reauth'])
</script>

<template>
  <UModal :open="open" :title="title" @update:open="!$event && emit('close')">
    <template #body>
      <UAlert color="warning" variant="subtle" :description="message" />
    </template>
    <template #footer>
      <div class="flex justify-end gap-2 w-full">
        <UButton label="Dismiss" variant="outline" color="neutral" size="sm" @click="emit('close')" />
        <UButton label="Re-authenticate" icon="i-lucide-log-in" size="sm" @click="emit('reauth')" />
      </div>
    </template>
  </UModal>
</template>
