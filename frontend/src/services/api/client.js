import axios from 'axios'
import { APP_CONFIG } from '@/config/app'

let onUnauthorizedHandler = null
const activeControllers = new Map()

export function setUnauthorizedHandler(handler) {
  onUnauthorizedHandler = handler
}

export function createCancellableSignal(key) {
  if (key && activeControllers.has(key)) {
    activeControllers.get(key).abort()
  }
  const controller = new window.AbortController()
  if (key) {
    activeControllers.set(key, controller)
  }
  return controller.signal
}

export function cancelRequest(key) {
  if (key && activeControllers.has(key)) {
    activeControllers.get(key).abort()
    activeControllers.delete(key)
  }
}

const apiClient = axios.create({
  baseURL: APP_CONFIG.apiBaseUrl,
  timeout: APP_CONFIG.defaultTimeoutMs,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (axios.isCancel(error) || error.code === 'ERR_CANCELED') {
      const cancelled = new Error('Request cancelled')
      cancelled.isCancelled = true
      return Promise.reject(cancelled)
    }

    const status = error.response?.status
    const requestUrl = error.config?.url || ''
    const isAuthAttempt = requestUrl.includes('/auth/login') || requestUrl.includes('/auth/init')

    if (status === 401 && !isAuthAttempt && onUnauthorizedHandler) {
      onUnauthorizedHandler()
    }

    const apiError = error.response?.data?.error
    const err = new Error(
      apiError?.message || error.response?.data?.detail || error.message || 'Network error'
    )
    err.code = apiError?.code || null
    err.details = apiError?.details || null
    err.status = status || null
    return Promise.reject(err)
  }
)

export default apiClient

