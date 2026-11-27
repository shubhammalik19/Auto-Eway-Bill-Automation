<script setup>
defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: 'Record Details' },
})

const emit = defineEmits(['close'])
</script>

<template>
  <UDrawer :open="open" direction="right" :title="title" @update:open="!$event && emit('close')">
    <template #body>
      <slot />
    </template>
    <template v-if="$slots.footer" #footer>
      <slot name="footer" />
    </template>
  </UDrawer>
</template>
