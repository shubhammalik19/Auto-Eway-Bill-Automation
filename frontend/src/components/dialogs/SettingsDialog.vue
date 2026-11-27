<script setup>
defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: 'Common Settings' },
})

const emit = defineEmits(['close', 'apply'])
</script>

<template>
  <UModal :open="open" :title="title" @update:open="!$event && emit('close')">
    <template #body>
      <slot />
    </template>
    <template #footer>
      <div class="flex justify-end gap-2 w-full">
        <UButton label="Cancel" variant="outline" color="neutral" size="sm" @click="emit('close')" />
        <UButton label="Apply Settings" icon="i-lucide-check" size="sm" @click="emit('apply')" />
      </div>
    </template>
  </UModal>
</template>
