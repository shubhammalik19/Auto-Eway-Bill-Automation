<script setup>
import { useRouter } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import SummaryCard from '@/components/common/SummaryCard.vue'
import PortalSessionStatus from '@/components/business/PortalSessionStatus.vue'
import { useAccountStore } from '@/stores/accountStore'
import { useAuthStore } from '@/stores/authStore'

const router = useRouter()
const accountStore = useAccountStore()
const authStore = useAuthStore()

async function handleReauth() {
  await authStore.logout()
  await router.push({ name: 'login' })
}
</script>

<template>
  <div class="accounts-page">
    <PageHeader title="GST Accounts & Session" subtitle="Account-isolated portal authentication and Playwright session controls">
      <template #actions>
        <UButton label="Refresh Session" icon="i-lucide-refresh-cw" size="sm" variant="outline" color="neutral" @click="accountStore.refreshAccountSession()" />
        <UButton label="Re-authenticate" icon="i-lucide-log-in" size="sm" @click="handleReauth" />
      </template>
    </PageHeader>

    <div class="stats-grid">
      <SummaryCard label="Active Portal Username" :value="accountStore.username || 'Not Signed In'" icon="i-lucide-user" />
      <SummaryCard label="GSTIN" :value="accountStore.gstin || 'Auto-detected on Portal'" icon="i-lucide-id-card" />
      <SummaryCard label="Session Status" :value="accountStore.sessionStatus" icon="i-lucide-shield" :tone="accountStore.isAuthenticated ? 'success' : 'danger'" />
    </div>

    <div class="app-card">
      <div class="account-detail-row">
        <div>
          <h3>Active Playwright Browser Session</h3>
          <p class="text-muted">All MySQL master records, sync batches, extensions, and vehicle updates are isolated per GST account.</p>
        </div>
        <PortalSessionStatus />
      </div>
    </div>
  </div>
</template>

<style scoped>
.accounts-page {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 0.75rem;
}

.account-detail-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
}

.account-detail-row h3 {
  font-size: 0.94rem;
  font-weight: 600;
  margin-bottom: 0.25rem;
}
</style>
