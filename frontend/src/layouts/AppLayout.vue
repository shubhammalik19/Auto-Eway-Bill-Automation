<script setup>
import { onMounted } from 'vue'
import { RouterView } from 'vue-router'
import AppSidebar from '@/components/layout/AppSidebar.vue'
import AppTopbar from '@/components/layout/AppTopbar.vue'
import { useSystemStore } from '@/stores/system'
import { useUiStore } from '@/stores/uiStore'

const systemStore = useSystemStore()
const uiStore = useUiStore()

onMounted(() => {
  systemStore.checkHealth()
})
</script>

<template>
  <div class="app-shell">
    <AppSidebar
      :collapsed="uiStore.sidebarCollapsed"
      :mobile-open="uiStore.mobileMenuOpen"
      @close-mobile="uiStore.mobileMenuOpen = false"
    />

    <div v-if="uiStore.mobileMenuOpen" class="mobile-backdrop" @click="uiStore.mobileMenuOpen = false" />

    <div class="main-area">
      <AppTopbar />
      <main class="content-area">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
  width: 100%;
  overflow-x: clip;
  background: var(--bg-app);
}

.main-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.content-area {
  flex: 1;
  padding: 1rem 1.25rem;
  width: 100%;
  min-width: 0;
}

.mobile-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.5);
  z-index: 40;
}
</style>

