import { defineStore } from 'pinia'
import { reactive, ref } from 'vue'
import {
  cancelConsolidatedSync,
  fetchConsolidatedEwayBills,
  fetchConsolidatedSyncJobs,
  retryConsolidatedSync,
  startConsolidatedSync,
} from '@/services/consolidatedService'

export const useConsolidatedEwayBillStore = defineStore('consolidatedEwayBills', () => {
  const items = ref([])
  const total = ref(0)
  const page = ref(1)
  const pageSize = ref(20)
  const totalPages = ref(1)

  const currentJob = ref(null)
  const loading = ref(false)
  const syncing = ref(false)
  const liveEvent = ref(null)
  const notification = ref(null)

  const filters = reactive({
    q: '',
    vehicle_number: '',
    status: '',
    sort_by: 'cewb_date',
    sort_dir: 'desc',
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
      if (filters.vehicle_number.trim()) params.vehicle_number = filters.vehicle_number.trim()
      if (filters.status) params.status = filters.status

      const data = await fetchConsolidatedEwayBills(params)
      items.value = data.items || []
      total.value = data.total || 0
      page.value = data.page || 1
      totalPages.value = data.total_pages || 1
    } catch (err) {
      notify('error', err.message)
    } finally {
      loading.value = false
    }
  }

  async function loadLatestJob() {
    try {
      const jobs = await fetchConsolidatedSyncJobs(1)
      currentJob.value = jobs.length ? jobs[0] : null
    } catch {
      // Ignore if no jobs yet
    }
  }

  function _openWs() {
    try {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const ws = new WebSocket(`${protocol}//${window.location.host}/api/ws/consolidated-sync`)
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          liveEvent.value = msg
          if (msg.job_id && (!currentJob.value || currentJob.value.id === msg.job_id)) {
            loadLatestJob()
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

  async function runSync(fromDate, toDate) {
    syncing.value = true
    liveEvent.value = { event: 'starting', message: 'Starting 5-day batch sync...' }
    clearNotification()
    const ws = _openWs()

    try {
      const job = await startConsolidatedSync(fromDate, toDate)
      currentJob.value = job
      if (job.status === 'completed') {
        notify(
          'success',
          `Synced ${job.total_fetched} records (${job.inserted_records} inserted, ${job.updated_records} updated).`
        )
      } else if (job.status === 'partial') {
        notify('error', `Sync finished with ${job.failed_batches} failed batch(es). You can retry them.`)
      } else if (job.status === 'cancelled') {
        notify('error', 'Sync was cancelled.')
      }
      await loadList()
    } catch (err) {
      notify('error', err.message)
      await loadLatestJob()
    } finally {
      if (ws) ws.close()
      syncing.value = false
      liveEvent.value = null
    }
  }

  async function cancelCurrentJob() {
    if (!currentJob.value?.id) return
    try {
      await cancelConsolidatedSync(currentJob.value.id)
      notify('error', 'Cancellation requested. Stopping after current batch...')
    } catch (err) {
      notify('error', err.message)
    }
  }

  async function retryFailedBatches() {
    if (!currentJob.value?.id) return
    syncing.value = true
    clearNotification()
    const ws = _openWs()
    try {
      const job = await retryConsolidatedSync(currentJob.value.id)
      currentJob.value = job
      notify(
        job.failed_batches > 0 ? 'error' : 'success',
        job.failed_batches > 0
          ? `Retry completed with ${job.failed_batches} failed batch(es).`
          : `All batches completed! Total fetched: ${job.total_fetched}.`
      )
      await loadList()
    } catch (err) {
      notify('error', err.message)
      await loadLatestJob()
    } finally {
      if (ws) ws.close()
      syncing.value = false
      liveEvent.value = null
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

  return {
    items,
    total,
    page,
    pageSize,
    totalPages,
    currentJob,
    loading,
    syncing,
    liveEvent,
    notification,
    filters,
    notify,
    clearNotification,
    loadList,
    loadLatestJob,
    runSync,
    cancelCurrentJob,
    retryFailedBatches,
    setSort,
  }
})

