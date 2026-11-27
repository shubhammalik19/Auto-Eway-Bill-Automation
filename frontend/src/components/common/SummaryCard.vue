<script setup>
defineProps({
  label: { type: String, required: true },
  value: { type: [String, Number], default: 0 },
  tone: { type: String, default: 'default' },
  icon: { type: String, default: '' },
})
</script>

<template>
  <div class="summary-card">
    <div class="summary-top">
      <span class="summary-label">{{ label }}</span>
      <UIcon v-if="icon" :name="icon" class="summary-icon" />
    </div>
    <strong class="summary-value" :class="`tone-${tone}`">{{ value }}</strong>
  </div>
</template>

<style scoped>
.summary-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 0.75rem 0.9rem;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  min-width: 0;
}

.summary-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.summary-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.summary-icon {
  font-size: 0.95rem;
  color: var(--text-muted);
}

.summary-value {
  font-size: 1.25rem;
  font-weight: 700;
  color: var(--text-primary);
}

.tone-primary { color: var(--color-primary); }
.tone-success { color: var(--status-success); }
.tone-warn { color: var(--status-warning); }
.tone-danger { color: var(--status-danger); }
.tone-info { color: var(--status-info); }
</style>
