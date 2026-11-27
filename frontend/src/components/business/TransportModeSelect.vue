<script setup>
import { TRANSPORT_MODES } from '@/constants/ewaybill'

defineProps({
  modelValue: { type: String, default: 'Road' },
})

const emit = defineEmits(['update:modelValue'])
</script>

<template>
  <USelect
    :model-value="modelValue"
    :items="TRANSPORT_MODES"
    value-key="value"
    size="sm"
    @update:model-value="emit('update:modelValue', $event)"
  />
</template>
