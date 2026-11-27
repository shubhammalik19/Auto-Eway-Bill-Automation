<script setup>
defineProps({
  icon: { type: String, default: 'i-lucide-inbox' },
  title: { type: String, default: 'No records found' },
  description: { type: String, default: 'Try adjusting your filters or sync fresh data from the portal.' },
})
</script>

<template>
  <div class="empty-state">
    <UIcon :name="icon" class="empty-icon" />
    <div class="empty-title">{{ title }}</div>
    <p class="empty-desc">{{ description }}</p>
    <div v-if="$slots.actions" class="empty-actions">
      <slot name="actions" />
    </div>
  </div>
</template>

<style scoped>
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 2rem 1rem;
  gap: 0.45rem;
  color: var(--text-secondary);
}

.empty-icon {
  font-size: 1.85rem;
  color: var(--text-muted);
}

.empty-title {
  font-size: 0.92rem;
  font-weight: 600;
  color: var(--text-primary);
}

.empty-desc {
  font-size: 0.82rem;
  max-width: 420px;
}

.empty-actions {
  display: flex;
  gap: 0.5rem;
  margin-top: 0.4rem;
}
</style>
