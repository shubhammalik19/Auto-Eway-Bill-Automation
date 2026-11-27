<script setup>
defineProps({
  modelValue: { type: String, default: '' },
  placeholder: { type: String, default: 'e.g. MH12AB1234' },
  invalid: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue'])

function handleInput(val) {
  emit('update:modelValue', String(val || '').toUpperCase().replace(/\s+/g, ''))
}
</script>

<template>
  <UInput
    :model-value="modelValue"
    size="sm"
    :color="invalid ? 'error' : 'neutral'"
    :placeholder="placeholder"
    class="mono"
    @update:model-value="handleInput"
  />
</template>
