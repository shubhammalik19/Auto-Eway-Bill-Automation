<template>
  <div class="table-toolbar">
    <div class="tt-left"><slot name="left" /></div>
    <div class="tt-right"><slot name="right" /></div>
  </div>
</template>

<style scoped>
.table-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}
.tt-left,
.tt-right {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}
</style>

