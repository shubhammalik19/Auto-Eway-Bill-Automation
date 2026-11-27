import apiClient from './api'

export async function startConsolidatedSync(fromDate, toDate) {
  const response = await apiClient.post(
    '/consolidated-ewaybills/sync',
    { from_date: fromDate, to_date: toDate },
    { timeout: 600000 }
  )
  return response.data
}

export async function cancelConsolidatedSync(jobId) {
  const response = await apiClient.post(`/consolidated-ewaybills/sync/${jobId}/cancel`)
  return response.data
}

export async function retryConsolidatedSync(jobId) {
  const response = await apiClient.post(
    `/consolidated-ewaybills/sync/${jobId}/retry`,
    {},
    { timeout: 600000 }
  )
  return response.data
}

export async function fetchConsolidatedSyncJobs(limit = 5) {
  const response = await apiClient.get('/consolidated-ewaybills/sync/jobs', { params: { limit } })
  return response.data
}

export async function fetchConsolidatedEwayBills(params) {
  const response = await apiClient.get('/consolidated-ewaybills', { params })
  return response.data
}

export async function fetchCewbGenerationStates() {
  const response = await apiClient.get('/consolidated-ewaybills/generation/states', { timeout: 45000 })
  return response.data
}

export async function previewCewbGeneration(rows, lookupPortal = true) {
  const response = await apiClient.post(
    '/consolidated-ewaybills/preview',
    { rows, lookup_portal: lookupPortal },
    { timeout: 120000 }
  )
  return response.data
}

export async function generateSingleCewb(rows, confirmVehicleWarning = false) {
  const response = await apiClient.post(
    '/consolidated-ewaybills/generate',
    { confirmed: true, confirm_vehicle_warning: confirmVehicleWarning, rows },
    { timeout: 180000 }
  )
  return response.data
}

export async function generateBulkCewb(rows, confirmVehicleWarning = false) {
  const response = await apiClient.post(
    '/consolidated-ewaybills/bulk-generate',
    { confirmed: true, confirm_vehicle_warning: confirmVehicleWarning, rows },
    { timeout: 600000 }
  )
  return response.data
}

export async function fetchCewbGenerationHistory(limit = 20) {
  const response = await apiClient.get('/consolidated-ewaybills/generation-history', {
    params: { limit },
  })
  return response.data
}

export async function downloadCewbTemplate(format = 'csv') {
  const response = await apiClient.get('/consolidated-ewaybills/generation/template', {
    params: { format },
    responseType: 'blob',
  })
  const url = URL.createObjectURL(response.data)
  const link = document.createElement('a')
  link.href = url
  link.download = `bulk_cewb_template.${format}`
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export async function importCewbFile(file) {
  const formData = new FormData()
  formData.append('file', file)
  const response = await apiClient.post('/consolidated-ewaybills/generation/import', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return response.data
}

