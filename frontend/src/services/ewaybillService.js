import apiClient from './api'

export async function bulkSearchEwayBills(rawInput) {
  const response = await apiClient.post(
    '/ewaybills/bulk-search',
    { raw_input: rawInput },
    { timeout: 120000 }
  )
  return response.data
}

function triggerBlobDownload(blob, filename) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export async function downloadSingleEwayBillPdf(ewbNo, detailed = false) {
  const response = await apiClient.get(`/ewaybills/${ewbNo}/pdf`, {
    params: { detailed },
    responseType: 'blob',
    timeout: 60000,
  })
  triggerBlobDownload(response.data, `ewb_${ewbNo}.pdf`)
}

export async function downloadBulkEwayBillPdfs(ewbNumbers, detailed = false) {
  const response = await apiClient.post(
    '/ewaybills/bulk-pdf',
    { eway_bill_numbers: ewbNumbers, detailed },
    { responseType: 'blob', timeout: 180000 }
  )
  triggerBlobDownload(response.data, 'ewaybills_pdfs.zip')
}

export async function syncExpiringEwayBills() {
  const response = await apiClient.post('/ewaybills/sync/expiring', {}, { timeout: 120000 })
  return response.data
}

export async function fetchEwayBills(params) {
  const response = await apiClient.get('/ewaybills', { params })
  return response.data
}

export async function fetchEwayBillsSummary() {
  const response = await apiClient.get('/ewaybills/summary')
  return response.data
}

export async function fetchEwayBillById(id) {
  const response = await apiClient.get(`/ewaybills/${id}`)
  return response.data
}

export async function fetchSyncHistory(limit = 10) {
  const response = await apiClient.get('/ewaybills/sync/history', { params: { limit } })
  return response.data
}

export async function fetchAssignedStateGroups() {
  const response = await apiClient.get('/assigned-ewaybills/states', { timeout: 45000 })
  return response.data
}

export async function startAssignedSync(payload) {
  const response = await apiClient.post('/assigned-ewaybills/sync', payload, { timeout: 600000 })
  return response.data
}

export async function cancelAssignedSync(jobId) {
  const response = await apiClient.post(`/assigned-ewaybills/sync/${jobId}/cancel`)
  return response.data
}

export async function resumeAssignedSync(jobId) {
  const response = await apiClient.post(`/assigned-ewaybills/sync/${jobId}/resume`, {}, { timeout: 600000 })
  return response.data
}

export async function fetchAssignedSyncJobs(limit = 5) {
  const response = await apiClient.get('/assigned-ewaybills/sync/jobs', { params: { limit } })
  return response.data
}

export async function fetchAutocompleteOptions() {
  const response = await apiClient.get('/ewaybills/autocomplete')
  return response.data
}
