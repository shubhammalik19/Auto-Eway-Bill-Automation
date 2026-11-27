import { defineStore } from 'pinia'
import { reactive, ref } from 'vue'
import {
  cancelAssignedSync,
  fetchAssignedStateGroups,
  fetchAssignedSyncJobs,
  fetchEwayBillById,
  fetchEwayBills,
  fetchEwayBillsSummary,
  fetchSyncHistory,
  resumeAssignedSync,
  startAssignedSync,
  syncExpiringEwayBills,
} from '@/services/ewaybillService'

export const useEwayBillStore = defineStore('ewayBills', () => {
  const items = ref([])
  const total = ref(0)
  const page = ref(1)
  const pageSize = ref(20)
  const totalPages = ref(1)

  const summary = ref({
    total_records: 0,
    expiring_today: 0,
    past_validity: 0,
    last_successful_sync_at: null,
  })
  const syncHistory = ref([])
  const selectedIds = ref([])

  const loading = ref(false)
  const syncing = ref(false)
  const syncProgress = ref(null)
  const notification = ref(null)

  // Assigned E-Way Bills (All States) state
  const stateGroups = ref([])
  const statesLoading = ref(false)
  const assignedJob = ref(null)
  const assignedSyncing = ref(false)
  const assignedLiveEvent = ref(null)

  const filters = reactive({
    q: '',
    status: '',
    validity_status: '',
    valid_date: '',
    sort_by: 'valid_until',
    sort_dir: 'asc',
  })

  function notify(type, message) {
    notification.value = { type, message }
  }

  function clearNotification() {
    notification.value = null
  }

  async function loadList() {
    loading.value = true
    try {
      const params = {
        page: page.value,
        page_size: pageSize.value,
        sort_by: filters.sort_by,
        sort_dir: filters.sort_dir,
      }
      if (filters.q.trim()) params.q = filters.q.trim()
      if (filters.status) params.status = filters.status
      if (filters.validity_status) params.validity_status = filters.validity_status
      if (filters.valid_date) params.valid_date = filters.valid_date

      const data = await fetchEwayBills(params)
      items.value = data.items || []
      total.value = data.total || 0
      page.value = data.page || 1
      totalPages.value = data.total_pages || 1
      selectedIds.value = []
    } catch (err) {
      notify('error', err.message)
    } finally {
      loading.value = false
    }
  }

  async function loadSummary() {
    try {
      summary.value = await fetchEwayBillsSummary()
    } catch {
      // Keep previous summary on transient errors
    }
  }

  async function loadSyncHistory() {
    try {
      syncHistory.value = await fetchSyncHistory(10)
    } catch {
      syncHistory.value = []
    }
  }

  async function loadDetail(id) {
    return await fetchEwayBillById(id)
  }

  async function runSync() {
    syncing.value = true
    syncProgress.value = { stage: 'starting', message: 'Starting sync...' }
    clearNotification()

    let ws = null
    try {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      ws = new WebSocket(`${protocol}//${window.location.host}/api/ws/expiring-sync`)
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          if (msg.event === 'progress') {
            syncProgress.value = msg
          }
        } catch {
          // Ignore malformed WS message
        }
      }
    } catch {
      ws = null
    }

    try {
      const result = await syncExpiringEwayBills()
      notify(
        'success',
        `Sync completed: ${result.total_records} total (${result.inserted_records} inserted, ${result.updated_records} updated).`
      )
      await Promise.all([loadSummary(), loadList(), loadSyncHistory()])
    } catch (err) {
      notify('error', err.message)
    } finally {
      if (ws) ws.close()
      syncing.value = false
      syncProgress.value = null
    }
  }

  function setSort(column) {
    if (filters.sort_by === column) {
      filters.sort_dir = filters.sort_dir === 'asc' ? 'desc' : 'asc'
    } else {
      filters.sort_by = column
      filters.sort_dir = 'asc'
    }
    page.value = 1
    loadList()
  }

  function toggleSelect(id) {
    if (selectedIds.value.includes(id)) {
      selectedIds.value = selectedIds.value.filter((x) => x !== id)
    } else {
      selectedIds.value = [...selectedIds.value, id]
    }
  }

  function toggleSelectAll() {
    if (selectedIds.value.length === items.value.length && items.value.length > 0) {
      selectedIds.value = []
    } else {
      selectedIds.value = items.value.map((r) => r.id)
    }
  }

  async function loadStateGroups() {
    statesLoading.value = true
    try {
      stateGroups.value = await fetchAssignedStateGroups()
    } catch (err) {
      notify('error', err.message)
    } finally {
      statesLoading.value = false
    }
  }

  async function loadLatestAssignedJob() {
    try {
      const jobs = await fetchAssignedSyncJobs(1)
      assignedJob.value = jobs.length ? jobs[0] : null
    } catch {
      // Ignore if none
    }
  }

  function _openAssignedWs() {
    try {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const ws = new WebSocket(`${protocol}//${window.location.host}/api/ws/assigned-sync`)
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          assignedLiveEvent.value = msg
          if (msg.job_id && (!assignedJob.value || assignedJob.value.id === msg.job_id)) {
            loadLatestAssignedJob()
          }
        } catch {
          // Ignore malformed WS message
        }
      }
      return ws
    } catch {
      return null
    }
  }

  async function runAssignedSync({ fromDate, toDate, dateBasis, selectedStates }) {
    assignedSyncing.value = true
    assignedLiveEvent.value = { event: 'starting', message: 'Starting all-states sync...' }
    clearNotification()
    const ws = _openAssignedWs()
    try {
      const job = await startAssignedSync({
        from_date: fromDate,
        to_date: toDate,
        date_basis: dateBasis,
        state_groups: selectedStates,
      })
      assignedJob.value = job
      notify(
        job.failed_batches > 0 ? 'error' : 'success',
        `Assigned sync ${job.status}: ${job.total_fetched} fetched (${job.records_inserted} inserted, ${job.records_updated} updated).`
      )
      await Promise.all([loadList(), loadSummary()])
    } catch (err) {
      notify('error', err.message)
      await loadLatestAssignedJob()
    } finally {
      if (ws) ws.close()
      assignedSyncing.value = false
      assignedLiveEvent.value = null
    }
  }

  async function cancelCurrentAssignedSync() {
    if (!assignedJob.value?.id) return
    try {
      await cancelAssignedSync(assignedJob.value.id)
      notify('error', 'Cancellation requested. Stopping after current batch...')
    } catch (err) {
      notify('error', err.message)
    }
  }

  async function resumeOrRetryAssignedSync() {
    if (!assignedJob.value?.id) return
    assignedSyncing.value = true
    clearNotification()
    const ws = _openAssignedWs()
    try {
      const job = await resumeAssignedSync(assignedJob.value.id)
      assignedJob.value = job
      notify(
        job.failed_batches > 0 ? 'error' : 'success',
        `Resume completed (${job.status}): ${job.total_fetched} fetched (${job.records_inserted} inserted, ${job.records_updated} updated).`
      )
      await Promise.all([loadList(), loadSummary()])
    } catch (err) {
      notify('error', err.message)
      await loadLatestAssignedJob()
    } finally {
      if (ws) ws.close()
      assignedSyncing.value = false
      assignedLiveEvent.value = null
    }
  }

  return {
    items,
    total,
    page,
    pageSize,
    totalPages,
    summary,
    syncHistory,
    selectedIds,
    loading,
    syncing,
    syncProgress,
    notification,
    filters,
    stateGroups,
    statesLoading,
    assignedJob,
    assignedSyncing,
    assignedLiveEvent,
    notify,
    clearNotification,
    loadList,
    loadSummary,
    loadSyncHistory,
    loadDetail,
    runSync,
    setSort,
    toggleSelect,
    toggleSelectAll,
    loadStateGroups,
    loadLatestAssignedJob,
    runAssignedSync,
    cancelCurrentAssignedSync,
    resumeOrRetryAssignedSync,
  }
})

