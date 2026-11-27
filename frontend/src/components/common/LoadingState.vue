<script setup>
defineProps({
  rows: { type: Number, default: 5 },
})
</script>

<template>
  <div class="loading-state">
    <USkeleton v-for="n in rows" :key="n" class="h-6 w-full" />
  </div>
</template>

<style scoped>
.loading-state {
  display: grid;
  gap: 0.6rem;
  padding: 0.75rem;
}
</style>
