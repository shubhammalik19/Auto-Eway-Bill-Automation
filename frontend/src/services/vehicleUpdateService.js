import apiClient from './api'

export async function previewVehicleUpdates(rows) {
  const response = await apiClient.post('/vehicle-updates/preview', { rows })
  return response.data
}

export async function submitBulkVehicleUpdates(rows) {
  const response = await apiClient.post(
    '/vehicle-updates/bulk',
    { confirmed: true, rows },
    { timeout: 600000 }
  )
  return response.data
}

export async function importVehicleFile(file) {
  const formData = new FormData()
  formData.append('file', file)
  const response = await apiClient.post('/vehicle-updates/import', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return response.data
}

export async function downloadVehicleTemplate(format = 'csv') {
  const response = await apiClient.get('/vehicle-updates/template', {
    params: { format },
    responseType: 'blob',
  })
  const url = URL.createObjectURL(response.data)
  const link = document.createElement('a')
  link.href = url
  link.download = `vehicle_update_template.${format}`
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export async function fetchVehicleUpdateHistory(bulkOperationId = null) {
  const params = {}
  if (bulkOperationId) params.bulk_operation_id = bulkOperationId
  const response = await apiClient.get('/vehicle-updates/history', { params })
  return response.data
}

