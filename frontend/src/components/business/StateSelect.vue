<script setup>
import { INDIAN_STATES } from '@/constants/ewaybill'

defineProps({
  modelValue: { type: String, default: '' },
  placeholder: { type: String, default: 'Select State' },
})

const emit = defineEmits(['update:modelValue'])
</script>

<template>
  <USelectMenu
    :model-value="modelValue"
    :items="INDIAN_STATES"
    size="sm"
    :placeholder="placeholder"
    @update:model-value="emit('update:modelValue', $event)"
  />
</template>
