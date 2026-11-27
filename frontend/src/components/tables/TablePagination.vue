<script setup>
defineProps({
  first: { type: Number, default: 0 },
  rows: { type: Number, default: 20 },
  totalRecords: { type: Number, default: 0 },
})

const emit = defineEmits(['page'])
</script>

<template>
  <UPagination
    :page="Math.floor(first / rows) + 1"
    :items-per-page="rows"
    :total="totalRecords"
    size="sm"
    @update:page="emit('page', { page: $event - 1, rows })"
  />
</template>
