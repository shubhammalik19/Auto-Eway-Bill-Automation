import { createRouter, createWebHistory } from 'vue-router'
import AppLayout from '@/layouts/AppLayout.vue'
import { useAuthStore } from '@/stores/authStore'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/pages/auth/LoginPage.vue'),
    meta: { guestOnly: true, title: 'Sign In' },
  },
  {
    path: '/',
    component: AppLayout,
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: { name: 'dashboard' } },
      {
        path: 'dashboard',
        name: 'dashboard',
        component: () => import('@/pages/dashboard/DashboardPage.vue'),
        meta: { title: 'Dashboard', breadcrumbs: ['Home', 'Dashboard'], requiresAuth: true },
      },
      {
        path: 'accounts',
        name: 'accounts',
        component: () => import('@/pages/accounts/AccountsPage.vue'),
        meta: { title: 'GST Accounts', breadcrumbs: ['Home', 'GST Accounts'], requiresAuth: true },
      },
      {
        path: 'ewaybills',
        name: 'ewaybills',
        component: () => import('@/pages/ewaybills/EwayBillsPage.vue'),
        meta: { title: 'E-Way Bill Master', breadcrumbs: ['Home', 'E-Way Bills', 'Master'], requiresAuth: true },
      },
      {
        path: 'ewaybills/expiring',
        name: 'expiring-ewaybills',
        component: () => import('@/pages/ewaybills/ExpiringEwayBills.vue'),
        meta: { title: 'Expiring E-Way Bills', breadcrumbs: ['Home', 'E-Way Bills', 'Expiring'], requiresAuth: true },
      },
      {
        path: 'ewaybills/assigned',
        name: 'assigned-ewaybills',
        component: () => import('@/pages/ewaybills/AssignedEwayBills.vue'),
        meta: { title: 'Assigned E-Way Bills', breadcrumbs: ['Home', 'E-Way Bills', 'Assigned'], requiresAuth: true },
      },
      {
        path: 'ewaybills/extend',
        name: 'bulk-extension',
        component: () => import('@/pages/ewaybills/BulkExtension.vue'),
        meta: { title: 'Bulk E-Way Bill Extension', breadcrumbs: ['Home', 'E-Way Bills', 'Bulk Extension'], requiresAuth: true },
      },
      {
        path: 'vehicle-update',
        name: 'vehicle-update',
        component: () => import('@/pages/ewaybills/BulkVehicleUpdate.vue'),
        meta: { title: 'Bulk Part-B Update', breadcrumbs: ['Home', 'E-Way Bills', 'Part-B Update'], requiresAuth: true },
      },
      {
        path: 'consolidated-ewaybills',
        name: 'consolidated-ewaybills',
        component: () => import('@/pages/consolidated/ConsolidatedEwayBills.vue'),
        meta: { title: 'Consolidated E-Way Bills', breadcrumbs: ['Home', 'Consolidated', 'Master'], requiresAuth: true },
      },
      {
        path: 'consolidated-ewaybills/generate',
        name: 'cewb-generation',
        component: () => import('@/pages/consolidated/CewbGeneration.vue'),
        meta: { title: 'Generate Consolidated EWB', breadcrumbs: ['Home', 'Consolidated', 'Generate'], requiresAuth: true },
      },
      {
        path: 'operations',
        name: 'operations',
        component: () => import('@/pages/operations/OperationsPage.vue'),
        meta: { title: 'Operations Log', breadcrumbs: ['Home', 'System', 'Operations Log'], requiresAuth: true },
      },
      {
        path: 'settings',
        name: 'settings',
        component: () => import('@/pages/settings/SettingsPage.vue'),
        meta: { title: 'Settings', breadcrumbs: ['Home', 'System', 'Settings'], requiresAuth: true },
      },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: { name: 'dashboard' },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const authStore = useAuthStore()
  if (!authStore.initialized) {
    await authStore.checkSession()
  }
  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    return { name: 'login' }
  }
  if (to.meta.guestOnly && authStore.isAuthenticated) {
    return { name: 'dashboard' }
  }
  return true
})

export default router
