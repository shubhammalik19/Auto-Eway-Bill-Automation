<script setup>
defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: 'Confirm Action' },
  confirmLabel: { type: String, default: 'Confirm' },
  cancelLabel: { type: String, default: 'Cancel' },
  confirmColor: { type: String, default: 'primary' },
  loading: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'confirm'])
</script>

<template>
  <UModal :open="open" :title="title" @update:open="!$event && emit('close')">
    <template #body>
      <slot />
    </template>
    <template #footer>
      <div class="flex justify-end gap-2 w-full">
        <UButton :label="cancelLabel" variant="outline" color="neutral" size="sm" :disabled="loading" @click="emit('close')" />
        <UButton :label="confirmLabel" :color="confirmColor" size="sm" :loading="loading" :disabled="disabled || loading" @click="emit('confirm')" />
      </div>
    </template>
  </UModal>
</template>
