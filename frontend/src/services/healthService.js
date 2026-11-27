import apiClient from './api'

export async function fetchHealthStatus() {
  const response = await apiClient.get('/health', {
    validateStatus: (status) => status === 200 || status === 503,
  })
  return response.data
}

