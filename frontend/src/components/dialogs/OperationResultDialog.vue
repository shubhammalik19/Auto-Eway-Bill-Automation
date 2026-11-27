<script setup>
defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: 'Operation Results' },
  succeeded: { type: Number, default: 0 },
  failed: { type: Number, default: 0 },
  summary: { type: String, default: '' },
})

const emit = defineEmits(['close'])
</script>

<template>
  <UModal :open="open" :title="title" @update:open="!$event && emit('close')">
    <template #body>
      <div class="res-body">
        <div class="res-counts">
          <span class="text-success"><strong>{{ succeeded }}</strong> Succeeded</span>
          <span class="text-danger"><strong>{{ failed }}</strong> Failed</span>
        </div>
        <p v-if="summary" class="text-muted">{{ summary }}</p>
        <slot />
      </div>
    </template>
    <template #footer>
      <div class="flex justify-end w-full">
        <UButton label="Close" size="sm" @click="emit('close')" />
      </div>
    </template>
  </UModal>
</template>

<style scoped>
.res-body {
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}
.res-counts {
  display: flex;
  gap: 1.25rem;
  font-size: 0.95rem;
}
</style>
