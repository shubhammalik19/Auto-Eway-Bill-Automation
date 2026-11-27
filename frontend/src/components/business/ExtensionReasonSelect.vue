<script setup>
import { EXTENSION_REASONS } from '@/constants/ewaybill'

defineProps({
  modelValue: { type: String, default: '99' },
})

const emit = defineEmits(['update:modelValue'])
</script>

<template>
  <USelect
    :model-value="modelValue"
    :items="EXTENSION_REASONS"
    value-key="value"
    size="sm"
    placeholder="Select Reason"
    @update:model-value="emit('update:modelValue', $event)"
  />
</template>
