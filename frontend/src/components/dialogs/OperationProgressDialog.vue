<script setup>
defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: 'Operation in Progress' },
  message: { type: String, default: 'Processing...' },
  completed: { type: Number, default: 0 },
  total: { type: Number, default: 0 },
  cancellable: { type: Boolean, default: true },
})

const emit = defineEmits(['cancel'])
</script>

<template>
  <UModal :open="open" :dismissible="false" :title="title">
    <template #body>
      <div class="op-progress">
        <p>{{ message }}</p>
        <UProgress :model-value="total > 0 ? Math.round((completed / total) * 100) : null" />
        <small v-if="total > 0" class="text-muted">{{ completed }} / {{ total }} completed</small>
      </div>
    </template>
    <template v-if="cancellable" #footer>
      <div class="flex justify-end w-full">
        <UButton label="Cancel" color="error" variant="outline" size="sm" @click="emit('cancel')" />
      </div>
    </template>
  </UModal>
</template>

<style scoped>
.op-progress {
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}
</style>
