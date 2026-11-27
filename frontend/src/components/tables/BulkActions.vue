<script setup>
defineProps({
  selectedCount: { type: Number, default: 0 },
})
</script>

<template>
  <div v-if="selectedCount > 0" class="bulk-actions-bar">
    <span class="bulk-count"><strong>{{ selectedCount }}</strong> selected</span>
    <div class="bulk-btns">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.bulk-actions-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.5rem 0.85rem;
  border-radius: var(--radius-md);
  background: var(--color-primary-soft);
  border: 1px solid #c7d2fe;
  flex-wrap: wrap;
}

.bulk-count {
  font-size: 0.84rem;
  color: var(--color-primary);
}

.bulk-btns {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  flex-wrap: wrap;
}
</style>

