<script setup>
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useAccountStore } from '@/stores/accountStore'

const accountStore = useAccountStore()
</script>

<template>
  <div class="portal-session-status">
    <StatusBadge
      :status="accountStore.isAuthenticated ? 'active' : 'expired'"
      :label="accountStore.isAuthenticated ? 'Portal Active' : 'Session Inactive'"
    />
  </div>
</template>

<style scoped>
.portal-session-status {
  display: inline-flex;
  align-items: center;
}
</style>

