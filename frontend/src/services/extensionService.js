import apiClient from './api'

export async function prepareExtensions(ewbNumbers) {
  const response = await apiClient.post(
    '/ewaybills/extension/prepare',
    { ewb_numbers: ewbNumbers },
    { timeout: 180000 }
  )
  return response.data
}

export async function validateExtensions(rows) {
  const response = await apiClient.post('/ewaybills/extension/validate', { rows })
  return response.data
}

export async function executeExtensions(rows) {
  const response = await apiClient.post(
    '/ewaybills/extension/execute',
    { confirmed: true, rows },
    { timeout: 600000 }
  )
  return response.data
}

export async function cancelExtensionJob(jobId) {
  const response = await apiClient.post(`/ewaybills/extension/jobs/${jobId}/cancel`)
  return response.data
}

export async function fetchExtensionJobs(limit = 10) {
  const response = await apiClient.get('/ewaybills/extension/jobs', { params: { limit } })
  return response.data
}

export async function fetchExtensionHistory(limit = 50) {
  const response = await apiClient.get('/ewaybills/extension/history', { params: { limit } })
  return response.data
}

