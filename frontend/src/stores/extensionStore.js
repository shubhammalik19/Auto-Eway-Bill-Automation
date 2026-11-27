import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  cancelExtensionJob,
  executeExtensions,
  fetchExtensionHistory,
  prepareExtensions,
  validateExtensions,
} from '@/services/extensionService'

export function inferStateFromPincode(pin) {
  const digits = String(pin || '').replace(/\D/g, '')
  if (digits.length < 2) return ''
  const p2 = Number(digits.slice(0, 2))
  const p3 = digits.length >= 3 ? Number(digits.slice(0, 3)) : 0
  if (p2 === 11) return 'DELHI'
  if (p2 === 12 || p2 === 13) return 'HARYANA'
  if (p2 >= 14 && p2 <= 16) return 'PUNJAB'
  if (p2 === 17) return 'HIMACHAL PRADESH'
  if (p2 === 18 || p2 === 19) return 'JAMMU AND KASHMIR'
  if (p2 >= 20 && p2 <= 28) return 'UTTAR PRADESH'
  if (p2 >= 30 && p2 <= 34) return 'RAJASTHAN'
  if (p2 >= 36 && p2 <= 39) return 'GUJARAT'
  if (p2 >= 40 && p2 <= 44) return 'MAHARASHTRA'
  if (p2 >= 45 && p2 <= 48) return 'MADHYA PRADESH'
  if (p2 === 49) return 'CHHATTISGARH'
  if (p2 === 50) return 'TELANGANA'
  if (p2 >= 51 && p2 <= 53) return 'ANDHRA PRADESH'
  if (p2 >= 56 && p2 <= 59) return 'KARNATAKA'
  if (p2 >= 60 && p2 <= 64) return 'TAMIL NADU'
  if (p2 >= 67 && p2 <= 69) return 'KERALA'
  if (p2 >= 70 && p2 <= 74) return 'WEST BENGAL'
  if (p2 >= 75 && p2 <= 77) return 'ODISHA'
  if (p2 === 78) return 'ASSAM'
  if (p2 === 79) {
    if (p3 >= 790 && p3 <= 792) return 'ARUNACHAL PRADESH'
    if (p3 === 793 || p3 === 794) return 'MEGHALAYA'
    if (p3 === 795) return 'MANIPUR'
    if (p3 === 796) return 'MIZORAM'
    if (p3 === 797 || p3 === 798) return 'NAGALAND'
    if (p3 === 799) return 'TRIPURA'
  }
  if (p2 >= 80 && p2 <= 82) return 'BIHAR'
  if (p2 >= 83 && p2 <= 85) return 'JHARKHAND'
  return ''
}

export function createEmptyExtensionRow() {
  return {
    selected: true,
    ewb_number: '',
    existing_validity: '',
    vehicle_number: '',
    current_place: '',
    current_pincode: '',
    current_state: '',
    source_pincode: '',
    destination_pincode: '',
    original_distance: '',
    remaining_distance: '',
    reason_code: '99',
    remarks: 'Due to transit',
    consignment_status: 'In Transit',
    transit_type: 'Road',
    transport_mode: 'Road',
    vehicle_type: 'Regular',
    trans_doc_no: '',
    trans_doc_date: '',
    consignor: '',
    consignee: '',
    cewb_number: '',
    validation_status: 'pending',
    operation_status: 'pending',
    new_validity: '',
    portal_response: '',
    dirtyFields: {},
  }
}

export const useExtensionStore = defineStore('extension', () => {
  const currentStep = ref(1)
  const selectedMasterEwbs = ref([])
  const rows = ref([])
  const validationSummary = ref(null)
  const preparing = ref(false)
  const executing = ref(false)
  const currentJobId = ref(null)
  const liveEvent = ref(null)
  const history = ref([])
  const notification = ref(null)

  function notify(type, message) {
    notification.value = { type, message }
  }

  function clearNotification() {
    notification.value = null
  }

  async function prepareFromEwbs(ewbNumbers, masterItems = []) {
    if (!ewbNumbers.length) {
      notify('error', 'Select at least one E-Way Bill to prepare.')
      return false
    }
    preparing.value = true
    clearNotification()
    try {
      const masterByEwb = new Map(
        (masterItems || []).map((m) => [String(m.ewb_number || '').replace(/\D/g, ''), m])
      )
      const data = await prepareExtensions(ewbNumbers)
      rows.value = (data.rows || []).map((r) => {
        const digits = String(r.ewb_number || '').replace(/\D/g, '')
        const master = masterByEwb.get(digits)
        const startPin = r.current_pincode || r.source_pincode || master?.from_pincode || ''
        const startState = r.current_state || r.source_state || inferStateFromPincode(startPin)
        const startPlace = r.current_place || r.source_place || master?.from_place || ''
        const remDist =
          r.remaining_distance !== null && r.remaining_distance !== undefined && r.remaining_distance !== ''
            ? r.remaining_distance
            : r.original_distance || ''

        return {
          ...createEmptyExtensionRow(),
          ...r,
          vehicle_number: r.vehicle_number || master?.vehicle_number || '',
          current_place: startPlace,
          current_pincode: startPin,
          current_state: startState,
          source_pincode: r.source_pincode || master?.from_pincode || '',
          destination_pincode: r.destination_pincode || master?.to_pincode || '',
          remaining_distance: remDist,
          reason_code: r.reason_code || '99',
          remarks: r.remarks || 'Due to transit',
          consignment_status: r.consignment_status || 'In Transit',
          operation_status: 'pending',
          new_validity: '',
          portal_response: '',
          dirtyFields: {},
        }
      })
      notify('success', `Prepared ${rows.value.length} E-Way Bill(s) from portal Print data.`)
      return true
    } catch (err) {
      notify('error', err.message)
      return false
    } finally {
      preparing.value = false
    }
  }

  function importRows(parsedRows) {
    if (!parsedRows.length) return
    const existingMap = new Map(
      rows.value.map((r, idx) => [String(r.ewb_number || '').replace(/\D/g, ''), idx])
    )
    for (const raw of parsedRows) {
      const digits = String(raw.ewb_number || '').replace(/\D/g, '')
      const base = createEmptyExtensionRow()
      const pin = String(raw.current_pincode || raw.source_pincode || '').replace(/\D/g, '').slice(0, 6)
      const merged = {
        ...base,
        ...raw,
        ewb_number: digits || String(raw.ewb_number || '').trim(),
        current_pincode: pin,
        current_state: raw.current_state || inferStateFromPincode(pin),
        reason_code: raw.reason_code || '99',
        remarks: raw.remarks || 'Due to transit',
      }
      if (digits && existingMap.has(digits)) {
        const idx = existingMap.get(digits)
        rows.value[idx] = { ...rows.value[idx], ...merged }
      } else {
        rows.value.push(merged)
      }
    }
    notify('success', `Imported ${parsedRows.length} row(s) into the extension grid.`)
  }

  function applySettingsToRows(settings, targetScope = 'selected', overwriteEdited = false) {
    rows.value = rows.value.map((r) => {
      const inScope = targetScope === 'all' || r.selected
      if (!inScope) return r
      const next = { ...r }
      const applyField = (field, value) => {
        if (!value) return
        if (!overwriteEdited && next.dirtyFields?.[field] && next[field]) return
        next[field] = value
      }
      applyField('reason_code', settings.default_reason)
      applyField('remarks', settings.default_remarks)
      applyField('consignment_status', settings.consignment_status)
      applyField('transit_type', settings.transit_type)
      applyField('transport_mode', settings.transport_mode)
      applyField('vehicle_type', settings.vehicle_type)
      if (!settings.reuse_vehicle) next.vehicle_number = ''
      if (!settings.reuse_trans_doc) {
        next.trans_doc_no = ''
        next.trans_doc_date = ''
      }
      return next
    })
  }

  async function runValidation() {
    clearNotification()
    const selected = rows.value.filter((r) => r.selected && r.ewb_number.trim())
    if (!selected.length) {
      notify('error', 'Select at least one row with an E-Way Bill number.')
      return null
    }
    try {
      const payloadRows = selected.map((r) => ({
        ...r,
        remaining_distance: r.remaining_distance ? Number(r.remaining_distance) : null,
      }))
      const summary = await validateExtensions(payloadRows)
      validationSummary.value = summary
      for (const vr of summary.rows || []) {
        const target = rows.value.find((r) => r.ewb_number.replace(/\D/g, '') === vr.ewb_number)
        if (target) {
          target.validation_status = vr.validation_status
        }
      }
      return summary
    } catch (err) {
      notify('error', err.message)
      return null
    }
  }

  function _openWs() {
    try {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const ws = new WebSocket(`${protocol}//${window.location.host}/api/ws/extension`)
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          liveEvent.value = msg
          if (msg.job_id) currentJobId.value = msg.job_id
          if (msg.event === 'row_started' || msg.event === 'row_finished') {
            const target = rows.value.find((r) => r.ewb_number.replace(/\D/g, '') === msg.ewb_number)
            if (target) {
              if (msg.event === 'row_started') {
                target.operation_status = 'processing'
              } else {
                target.operation_status = msg.execution_status
                if (msg.new_validity) target.new_validity = msg.new_validity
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

  async function executeConfirmed() {
    const selected = rows.value.filter((r) => r.selected && r.ewb_number.trim())
    if (!selected.length) return
    executing.value = true
    liveEvent.value = { event: 'starting', message: 'Starting sequential E-Way Bill extensions...' }
    clearNotification()
    const ws = _openWs()

    try {
      const payloadRows = selected.map((r) => ({
        ...r,
        remaining_distance: r.remaining_distance ? Number(r.remaining_distance) : null,
      }))
      const job = await executeExtensions(payloadRows)
      currentJobId.value = job.id
      for (const item of job.items || []) {
        const target = rows.value.find((r) => r.ewb_number.replace(/\D/g, '') === item.ewb_number)
        if (target) {
          target.operation_status = item.execution_status
          if (item.new_validity) target.new_validity = item.new_validity
          target.portal_response = item.portal_response || ''
        }
      }
      notify(
        job.failed_records > 0 ? 'error' : 'success',
        `Extension Job #${job.id} (${job.status}): ${job.succeeded_records} succeeded, ${job.failed_records} failed.`
      )
      await loadHistory()
    } catch (err) {
      notify('error', err.message)
    } finally {
      if (ws) ws.close()
      executing.value = false
      liveEvent.value = null
    }
  }

  async function cancelActiveJob() {
    if (!currentJobId.value) return
    try {
      await cancelExtensionJob(currentJobId.value)
      notify('error', 'Cancellation requested. Stopping after current record...')
    } catch (err) {
      notify('error', err.message)
    }
  }

  async function loadHistory() {
    try {
      history.value = await fetchExtensionHistory(50)
    } catch {
      history.value = []
    }
  }

  return {
    currentStep,
    selectedMasterEwbs,
    rows,
    validationSummary,
    preparing,
    executing,
    currentJobId,
    liveEvent,
    history,
    notification,
    notify,
    clearNotification,
    prepareFromEwbs,
    importRows,
    applySettingsToRows,
    runValidation,
    executeConfirmed,
    cancelActiveJob,
    loadHistory,
  }
})

