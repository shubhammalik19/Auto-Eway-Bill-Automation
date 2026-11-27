<script setup>
defineProps({
  fromDate: { type: String, default: '' },
  toDate: { type: String, default: '' },
  fromLabel: { type: String, default: 'From' },
  toLabel: { type: String, default: 'To' },
})

const emit = defineEmits(['update:fromDate', 'update:toDate'])
</script>

<template>
  <div class="date-range-filter">
    <label class="dr-field">
      <span class="dr-label">{{ fromLabel }}</span>
      <input
        :value="fromDate"
        type="date"
        class="app-control"
        @input="emit('update:fromDate', $event.target.value)"
      />
    </label>
    <label class="dr-field">
      <span class="dr-label">{{ toLabel }}</span>
      <input
        :value="toDate"
        type="date"
        class="app-control"
        @input="emit('update:toDate', $event.target.value)"
      />
    </label>
  </div>
</template>

<style scoped>
.date-range-filter {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.dr-field {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.dr-label {
  font-size: 0.78rem;
  color: var(--text-secondary);
  font-weight: 600;
}
</style>

