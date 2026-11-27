<script setup>
import { RouterLink } from 'vue-router'
import { APP_CONFIG } from '@/config/app'

defineProps({
  collapsed: { type: Boolean, default: false },
  mobileOpen: { type: Boolean, default: false },
})

const emit = defineEmits(['close-mobile'])

const navSections = [
  {
    label: 'Overview',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: 'i-lucide-home' },
      { to: '/accounts', label: 'GST Accounts', icon: 'i-lucide-id-card' },
    ],
  },
  {
    label: 'E-Way Bills',
    items: [
      { to: '/ewaybills', label: 'E-Way Bill Master', icon: 'i-lucide-list' },
      { to: '/ewaybills/expiring', label: 'Expiring E-Way Bills', icon: 'i-lucide-clock' },
      { to: '/ewaybills/assigned', label: 'Assigned E-Way Bills', icon: 'i-lucide-map-pin' },
      { to: '/ewaybills/extend', label: 'Bulk Extension', icon: 'i-lucide-calendar-plus' },
      { to: '/vehicle-update', label: 'Bulk Part-B Update', icon: 'i-lucide-truck' },
    ],
  },
  {
    label: 'Consolidated',
    items: [
      { to: '/consolidated-ewaybills', label: 'Consolidated EWBs', icon: 'i-lucide-folder' },
      { to: '/consolidated-ewaybills/generate', label: 'Generate CEWB', icon: 'i-lucide-plus-circle' },
    ],
  },
  {
    label: 'System',
    items: [
      { to: '/operations', label: 'Operations Log', icon: 'i-lucide-history' },
      { to: '/settings', label: 'Settings', icon: 'i-lucide-settings' },
    ],
  },
]
</script>

<template>
  <aside class="app-sidebar" :class="{ collapsed, 'mobile-open': mobileOpen }">
    <div class="sidebar-brand">
      <span class="brand-mark">EW</span>
      <div v-if="!collapsed" class="brand-text">
        <div class="brand-title">EWayBill</div>
        <div class="brand-sub">AutoExtend</div>
      </div>
      <button class="mobile-close" aria-label="Close navigation" @click="emit('close-mobile')">
        <UIcon name="i-lucide-x" />
      </button>
    </div>

    <nav class="sidebar-nav">
      <div v-for="section in navSections" :key="section.label" class="nav-section">
        <div v-if="!collapsed" class="nav-section-label">{{ section.label }}</div>
        <RouterLink
          v-for="item in section.items"
          :key="item.to"
          :to="item.to"
          class="nav-link"
          exact-active-class="nav-link-active"
          :title="collapsed ? item.label : undefined"
          @click="emit('close-mobile')"
        >
          <UIcon :name="item.icon" class="nav-icon" />
          <span v-if="!collapsed" class="truncate">{{ item.label }}</span>
        </RouterLink>
      </div>
    </nav>

    <div class="sidebar-footer">
      <span v-if="!collapsed" class="version-tag">v{{ APP_CONFIG.version }} · Enterprise</span>
      <span v-else class="version-tag">v{{ APP_CONFIG.version }}</span>
    </div>
  </aside>
</template>

<style scoped>
.app-sidebar {
  width: var(--sidebar-width);
  background: var(--color-sidebar);
  color: #f8fafc;
  display: flex;
  flex-direction: column;
  padding: 0.9rem 0.7rem;
  flex-shrink: 0;
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  transition: width 0.18s ease;
  border-right: 1px solid rgba(255, 255, 255, 0.06);
}

.app-sidebar.collapsed {
  width: var(--sidebar-collapsed-width);
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0.25rem 0.35rem 1rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  margin-bottom: 0.75rem;
}

.brand-mark {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: var(--color-primary);
  display: grid;
  place-items: center;
  font-weight: 700;
  font-size: 0.85rem;
  flex-shrink: 0;
}

.brand-title {
  font-weight: 700;
  font-size: 0.95rem;
  line-height: 1.2;
}

.brand-sub {
  font-size: 0.72rem;
  color: #94a3b8;
}

.mobile-close {
  display: none;
  margin-left: auto;
  background: transparent;
  border: none;
  color: #cbd5e1;
  cursor: pointer;
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  flex: 1;
}

.nav-section {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.nav-section-label {
  font-size: 0.68rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: #64748b;
  padding: 0.15rem 0.6rem;
}

.nav-link {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0.5rem 0.65rem;
  border-radius: 7px;
  color: #cbd5e1;
  text-decoration: none;
  font-size: 0.84rem;
  font-weight: 500;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.app-sidebar.collapsed .nav-link {
  justify-content: center;
  padding: 0.55rem;
}

.nav-link:hover {
  background: var(--color-sidebar-hover);
  color: #ffffff;
}

.nav-link-active {
  background: var(--color-primary);
  color: #ffffff;
}

.nav-icon {
  font-size: 1rem;
  flex-shrink: 0;
}

.sidebar-footer {
  padding-top: 0.75rem;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  text-align: center;
}

.version-tag {
  font-size: 0.72rem;
  color: #94a3b8;
}

@media (max-width: 768px) {
  .app-sidebar {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    z-index: 50;
    transform: translateX(-100%);
    transition: transform 0.2s ease;
  }

  .app-sidebar.mobile-open {
    transform: translateX(0);
  }

  .mobile-close {
    display: inline-flex;
  }
}
</style>
