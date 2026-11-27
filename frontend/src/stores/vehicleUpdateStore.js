import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  fetchVehicleUpdateHistory,
  importVehicleFile,
  previewVehicleUpdates,
  submitBulkVehicleUpdates,
} from '@/services/vehicleUpdateService'

export function createEmptyVehicleRow() {
  return {
    ewb_number: '',
    transport_mode: 'Road',
    vehicle_number: '',
    place_of_change: '',
    reason_code: '', // Unselected by default
    trans_doc_no: '',
    trans_doc_date: '',
    execution_status: 'pending',
    portal_response: '',
  }
}

export const useVehicleUpdateStore = defineStore('vehicleUpdates', () => {
  const rows = ref([createEmptyVehicleRow(), createEmptyVehicleRow(), createEmptyVehicleRow()])
  const preview = ref(null)
  const submitting = ref(false)
  const liveEvent = ref(null)
  const lastBulkOperationId = ref(null)
  const history = ref([])
  const notification = ref(null)

  function notify(type, message) {
    notification.value = { type, message }
  }

  function clearNotification() {
    notification.value = null
  }

  function nonEmptyRows() {
    return rows.value.filter(
      (r) =>
        r.ewb_number.trim() ||
        r.vehicle_number.trim() ||
        r.place_of_change.trim() ||
        r.reason_code
    )
  }

  async function runPreview() {
    clearNotification()
    const active = nonEmptyRows()
    if (!active.length) {
      notify('error', 'Please enter at least one E-Way Bill row.')
      return null
    }
    try {
      const data = await previewVehicleUpdates(active)
      preview.value = data
      return data
    } catch (err) {
      notify('error', err.message)
      return null
    }
  }

  function _openWs() {
    try {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const ws = new WebSocket(`${protocol}//${window.location.host}/api/ws/vehicle-update`)
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          liveEvent.value = msg
          if (msg.event === 'row_finished' || msg.event === 'row_started') {
            const target = rows.value.find(
              (r) => r.ewb_number.replace(/\D/g, '') === msg.ewb_number
            )
            if (target) {
              if (msg.event === 'row_started') {
                target.execution_status = 'verifying'
              } else {
                target.execution_status = msg.execution_status
                target.portal_response = msg.portal_response || ''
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

  async function submitConfirmed() {
    const active = nonEmptyRows()
    if (!active.length) return
    submitting.value = true
    liveEvent.value = { event: 'starting', message: 'Starting sequential Part-B updates...' }
    clearNotification()
    const ws = _openWs()

    try {
      const data = await submitBulkVehicleUpdates(active)
      lastBulkOperationId.value = data.bulk_operation_id
      for (const res of data.results) {
        const target = rows.value.find(
          (r) => r.ewb_number.replace(/\D/g, '') === res.ewb_number
        )
        if (target) {
          target.execution_status = res.execution_status
          target.portal_response = res.portal_response || ''
        }
      }
      preview.value = null
      notify(
        data.failed > 0 ? 'error' : 'success',
        `Operation ${data.bulk_operation_id}: ${data.succeeded} verified, ${data.failed} failed.`
      )
      await loadHistory()
    } catch (err) {
      notify('error', err.message)
    } finally {
      if (ws) ws.close()
      submitting.value = false
      liveEvent.value = null
    }
  }

  async function importFile(file) {
    clearNotification()
    try {
      const data = await importVehicleFile(file)
      const imported = (data.rows || []).map((r) => ({
        ewb_number: r.ewb_number || '',
        transport_mode: r.transport_mode || 'Road',
        vehicle_number: r.vehicle_number || '',
        place_of_change: r.place_of_change || '',
        reason_code: r.reason_code || '',
        trans_doc_no: r.trans_doc_no || '',
        trans_doc_date: r.trans_doc_date || '',
        execution_status: 'pending',
        portal_response: '',
      }))
      if (imported.length) {
        rows.value = [...imported, createEmptyVehicleRow()]
        notify('success', `Imported ${imported.length} row(s) from ${file.name}.`)
      } else {
        notify('error', 'No valid rows found in uploaded file.')
      }
    } catch (err) {
      notify('error', err.message)
    }
  }

  async function loadHistory() {
    try {
      history.value = await fetchVehicleUpdateHistory()
    } catch {
      history.value = []
    }
  }

  return {
    rows,
    preview,
    submitting,
    liveEvent,
    lastBulkOperationId,
    history,
    notification,
    notify,
    clearNotification,
    nonEmptyRows,
    runPreview,
    submitConfirmed,
    importFile,
    loadHistory,
  }
})

