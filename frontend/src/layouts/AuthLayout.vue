<template>
  <div class="auth-layout">
    <slot />
  </div>
</template>

<style scoped>
.auth-layout {
  min-height: 100vh;
  width: 100%;
  display: grid;
  place-items: center;
  padding: 1.5rem;
  background: var(--bg-app);
}
</style>

