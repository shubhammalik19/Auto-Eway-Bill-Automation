import apiClient from './api'

export async function fetchDevDefaults() {
  const response = await apiClient.get('/auth/dev-defaults')
  return response.data
}

export async function initPortalAuth() {
  const response = await apiClient.post('/auth/init')
  return response.data
}

export async function refreshPortalCaptcha(challengeId) {
  const response = await apiClient.post('/auth/captcha/refresh', {
    challenge_id: challengeId,
  })
  return response.data
}

export async function loginWithPortal({ challengeId, username, password, captcha }) {
  const response = await apiClient.post('/auth/login', {
    challenge_id: challengeId,
    username,
    password,
    captcha,
  })
  return response.data
}

export async function fetchPortalSession() {
  const response = await apiClient.get('/auth/session')
  return response.data
}

export async function logoutPortalSession() {
  const response = await apiClient.post('/auth/logout')
  return response.data
}

