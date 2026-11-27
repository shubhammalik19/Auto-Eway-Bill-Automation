<script setup>
defineProps({
  message: { type: String, required: true },
})
</script>

<template>
  <UAlert color="error" variant="subtle" :description="message">
    <template v-if="$slots.actions" #actions>
      <slot name="actions" />
    </template>
  </UAlert>
</template>
