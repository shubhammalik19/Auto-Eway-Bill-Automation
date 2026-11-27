<script setup>
import { computed } from 'vue'
import { STATUS_SEVERITY_MAP } from '@/constants/ewaybill'

const props = defineProps({
  status: { type: String, default: 'pending' },
  label: { type: String, default: '' },
})

const color = computed(() => {
  const key = String(props.status || '').toLowerCase()
  return STATUS_SEVERITY_MAP[key] || 'neutral'
})
</script>

<template>
  <UBadge :color="color" variant="subtle" size="sm">
    {{ label || status || 'pending' }}
  </UBadge>
</template>
