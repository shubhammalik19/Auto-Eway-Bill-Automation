<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  modelValue: { type: String, default: '' },
  placeholder: { type: String, default: 'Search...' },
  debounceMs: { type: Number, default: 300 },
})

const emit = defineEmits(['update:modelValue', 'search'])
const localVal = ref(props.modelValue)
let timer = null

watch(
  () => props.modelValue,
  (val) => {
    localVal.value = val
  }
)

function handleInput(val) {
  localVal.value = val
  emit('update:modelValue', val)
  if (timer) clearTimeout(timer)
  timer = setTimeout(() => emit('search', val), props.debounceMs)
}
</script>

<template>
  <UInput
    :model-value="localVal"
    icon="i-lucide-search"
    size="sm"
    :placeholder="placeholder"
    class="min-w-[190px]"
    @update:model-value="handleInput"
  />
</template>
