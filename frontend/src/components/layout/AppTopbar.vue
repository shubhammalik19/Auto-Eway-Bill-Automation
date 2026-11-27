<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PortalSessionStatus from '@/components/business/PortalSessionStatus.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import { useAuthStore } from '@/stores/authStore'
import { useAccountStore } from '@/stores/accountStore'
import { useSystemStore } from '@/stores/system'
import { useUiStore } from '@/stores/uiStore'
import { formatDateTime } from '@/utils/formatters'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const accountStore = useAccountStore()
const systemStore = useSystemStore()
const uiStore = useUiStore()

const unreadCount = computed(() => uiStore.notifications.filter((n) => !n.read).length)
const breadcrumbs = computed(() => route.meta.breadcrumbs || ['Home', route.meta.title || 'Workspace'])

async function handleLogout() {
  await authStore.logout()
  await router.push({ name: 'login' })
}
</script>

<template>
  <header class="app-topbar">
    <div class="topbar-left">
      <UButton
        icon="i-lucide-panel-left"
        variant="ghost"
        color="neutral"
        size="sm"
        class="desktop-collapse-btn"
        aria-label="Toggle sidebar"
        @click="uiStore.toggleSidebar()"
      />
      <UButton
        icon="i-lucide-menu"
        variant="ghost"
        color="neutral"
        size="sm"
        class="mobile-menu-btn"
        aria-label="Open navigation"
        @click="uiStore.mobileMenuOpen = true"
      />

      <div class="title-block">
        <div class="breadcrumbs">
          <span v-for="(crumb, idx) in breadcrumbs" :key="crumb" class="crumb">
            <span v-if="idx > 0" class="crumb-sep">/</span>
            <span>{{ crumb }}</span>
          </span>
        </div>
        <h1 class="topbar-title">{{ route.meta.title || 'E-Way Bill Automation' }}</h1>
      </div>
    </div>

    <div class="topbar-right">
      <StatusBadge
        v-if="systemStore.health"
        :status="systemStore.health.database?.connected ? 'active' : 'expired'"
        :label="systemStore.health.database?.connected ? 'API & MySQL Ready' : 'DB Disconnected'"
      />
      <PortalSessionStatus />

      <span v-if="accountStore.username" class="account-pill mono" :title="accountStore.gstin || accountStore.username">
        <UIcon name="i-lucide-user" /> {{ accountStore.username }}
      </span>

      <UButton
        :icon="uiStore.darkMode ? 'i-lucide-sun' : 'i-lucide-moon'"
        variant="ghost"
        color="neutral"
        size="sm"
        aria-label="Toggle dark mode"
        @click="uiStore.toggleDarkMode()"
      />

      <UPopover @update:open="$event && uiStore.markAllRead()">
        <div class="notif-wrap">
          <UButton icon="i-lucide-bell" variant="ghost" color="neutral" size="sm" aria-label="Notifications" />
          <UBadge v-if="unreadCount > 0" :label="String(unreadCount)" color="error" size="xs" class="notif-badge" />
        </div>

        <template #content>
          <div class="notif-panel">
            <div class="notif-header">
              <strong>Notification Centre</strong>
              <UButton label="Clear" variant="ghost" size="xs" @click="uiStore.clearNotifications()" />
            </div>
            <div v-if="!uiStore.notifications.length" class="text-muted notif-empty">
              No recent notifications.
            </div>
            <div v-else class="notif-list">
              <div v-for="n in uiStore.notifications" :key="n.id" class="notif-item">
                <div class="notif-item-top">
                  <strong>{{ n.title }}</strong>
                  <small class="text-muted">{{ formatDateTime(n.timestamp) }}</small>
                </div>
                <p v-if="n.detail" class="text-muted">{{ n.detail }}</p>
              </div>
            </div>
          </div>
        </template>
      </UPopover>

      <UButton
        label="Logout"
        icon="i-lucide-log-out"
        variant="outline"
        color="neutral"
        size="sm"
        :loading="authStore.loading"
        @click="handleLogout"
      />
    </div>
  </header>
</template>

<style scoped>
.app-topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  height: var(--topbar-height);
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 1rem;
  gap: 0.75rem;
}

.topbar-left,
.topbar-right {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  min-width: 0;
}

.mobile-menu-btn {
  display: none;
}

.title-block {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.breadcrumbs {
  display: flex;
  align-items: center;
  gap: 0.3rem;
  font-size: 0.7rem;
  color: var(--text-muted);
}

.crumb-sep {
  margin-right: 0.3rem;
}

.topbar-title {
  font-size: 0.98rem;
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1.2;
}

.account-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.78rem;
  font-weight: 600;
  padding: 0.25rem 0.6rem;
  border-radius: 9999px;
  border: 1px solid var(--border-color);
  background: var(--bg-subtle);
}

.notif-wrap {
  position: relative;
  display: inline-flex;
}

.notif-badge {
  position: absolute;
  top: -2px;
  right: -2px;
}

.notif-panel {
  width: 300px;
  padding: 0.75rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.notif-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 0.35rem;
}

.notif-empty {
  padding: 1rem 0;
  text-align: center;
  font-size: 0.82rem;
}

.notif-list {
  max-height: 260px;
  overflow-y: auto;
  display: grid;
  gap: 0.5rem;
}

.notif-item {
  font-size: 0.8rem;
  padding-bottom: 0.45rem;
  border-bottom: 1px solid var(--border-color);
}

.notif-item-top {
  display: flex;
  justify-content: space-between;
  gap: 0.5rem;
}

@media (max-width: 768px) {
  .desktop-collapse-btn,
  .account-pill {
    display: none;
  }

  .mobile-menu-btn {
    display: inline-flex;
  }
}
</style>
