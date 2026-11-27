import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  fetchCewbGenerationHistory,
  fetchCewbGenerationStates,
  generateBulkCewb,
  generateSingleCewb,
  importCewbFile,
  previewCewbGeneration,
} from '@/services/consolidatedService'

export function createEmptyCewbRow(groupId = 'G1') {
  return {
    group_id: groupId,
    transport_mode: 'Road',
    from_state: '',
    from_place: '',
    vehicle_number: '',
    ewb_number: '',
    validation_status: 'pending',
    generated_cewb_number: '',
    portal_response: '',
  }
}

export const useCewbGenerationStore = defineStore('cewbGeneration', () => {
  const states = ref([])
  const statesLoading = ref(false)
  const bulkRows = ref([createEmptyCewbRow('G1'), createEmptyCewbRow('G1')])
  const preview = ref(null)
  const loading = ref(false)
  const generating = ref(false)
  const liveEvent = ref(null)
  const history = ref([])
  const notification = ref(null)

  function notify(type, message) {
    notification.value = { type, message }
  }

  function clearNotification() {
    notification.value = null
  }

  async function loadStates() {
    statesLoading.value = true
    try {
      states.value = await fetchCewbGenerationStates()
    } catch (err) {
      notify('error', err.message)
    } finally {
      statesLoading.value = false
    }
  }

  async function loadHistory() {
    try {
      history.value = await fetchCewbGenerationHistory(20)
    } catch {
      history.value = []
    }
  }

  function _openWs() {
    try {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const ws = new WebSocket(`${protocol}//${window.location.host}/api/ws/cewb-generation`)
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          liveEvent.value = msg
          if (msg.event === 'group_finished') {
            for (const row of bulkRows.value) {
              if (row.group_id === msg.group_id) {
                row.validation_status = msg.execution_status
                row.generated_cewb_number = msg.generated_cewb_number || ''
                row.portal_response = msg.portal_response || ''
              }
            }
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

  async function runPreview(rows, lookupPortal = true) {
    loading.value = true
    clearNotification()
    try {
      const data = await previewCewbGeneration(rows, lookupPortal)
      preview.value = data
      return data
    } catch (err) {
      notify('error', err.message)
      return null
    } finally {
      loading.value = false
    }
  }

  async function submitSingle(rows, confirmVehicleWarning = false) {
    generating.value = true
    clearNotification()
    const ws = _openWs()
    try {
      const job = await generateSingleCewb(rows, confirmVehicleWarning)
      preview.value = null
      const g = job.groups?.[0]
      if (g?.execution_status === 'verified_success') {
        notify('success', `Generated Consolidated E-Way Bill: ${g.generated_cewb_number}`)
      } else {
        notify('error', g?.portal_response || 'Generation did not succeed.')
      }
      await loadHistory()
      return job
    } catch (err) {
      notify('error', err.message)
      return null
    } finally {
      if (ws) ws.close()
      generating.value = false
      liveEvent.value = null
    }
  }

  async function submitBulk(rows, confirmVehicleWarning = false) {
    generating.value = true
    clearNotification()
    const ws = _openWs()
    try {
      const job = await generateBulkCewb(rows, confirmVehicleWarning)
      preview.value = null
      for (const g of job.groups || []) {
        for (const r of bulkRows.value) {
          if (r.group_id === g.group_id) {
            r.validation_status = g.execution_status
            r.generated_cewb_number = g.generated_cewb_number || ''
            r.portal_response = g.portal_response || ''
          }
        }
      }
      notify(
        job.failed_groups > 0 ? 'error' : 'success',
        `Bulk CEWB Job #${job.id} (${job.status}): ${job.succeeded_groups} succeeded, ${job.failed_groups} failed.`
      )
      await loadHistory()
      return job
    } catch (err) {
      notify('error', err.message)
      return null
    } finally {
      if (ws) ws.close()
      generating.value = false
      liveEvent.value = null
    }
  }

  async function importFile(file) {
    clearNotification()
    try {
      const data = await importCewbFile(file)
      const imported = (data.rows || []).map((r) => ({
        group_id: r.group_id || 'G1',
        transport_mode: r.transport_mode || 'Road',
        from_state: r.from_state || '',
        from_place: r.from_place || '',
        vehicle_number: r.vehicle_number || '',
        ewb_number: r.ewb_number || '',
        validation_status: 'pending',
        generated_cewb_number: '',
        portal_response: '',
      }))
      if (imported.length) {
        bulkRows.value = [...imported, createEmptyCewbRow('G1')]
        notify('success', `Imported ${imported.length} row(s) from ${file.name}.`)
      } else {
        notify('error', 'No valid rows found in file.')
      }
    } catch (err) {
      notify('error', err.message)
    }
  }

  return {
    states,
    statesLoading,
    bulkRows,
    preview,
    loading,
    generating,
    liveEvent,
    history,
    notification,
    notify,
    clearNotification,
    loadStates,
    loadHistory,
    runPreview,
    submitSingle,
    submitBulk,
    importFile,
  }
})

