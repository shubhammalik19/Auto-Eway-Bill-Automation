<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  columns: { type: Array, required: true },
})

const emit = defineEmits(['update:modelValue'])

const items = computed(() =>
  props.columns.map((c) => ({ label: c.header, value: c.field }))
)

const visibleFields = computed(() =>
  props.columns.map((c) => c.field).filter((f) => !props.modelValue.includes(f))
)

function handleChange(selected) {
  const nextVisible = Array.isArray(selected) ? selected : []
  const hidden = props.columns.map((c) => c.field).filter((f) => !nextVisible.includes(f))
  emit('update:modelValue', hidden)
}
</script>

<template>
  <USelectMenu
    :model-value="visibleFields"
    :items="items"
    value-key="value"
    multiple
    size="sm"
    placeholder="Columns"
    class="min-w-[140px]"
    @update:model-value="handleChange"
  />
</template>
