import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  fetchPortalSession,
  initPortalAuth,
  loginWithPortal,
  logoutPortalSession,
  refreshPortalCaptcha,
} from '@/services/authService'

export const useAuthStore = defineStore('auth', () => {
  const isAuthenticated = ref(false)
  const account = ref(null)
  const challengeId = ref(null)
  const captchaImage = ref(null)
  const sessionStatus = ref('unauthenticated')
  const loading = ref(false)
  const captchaLoading = ref(false)
  const error = ref(null)
  const initialized = ref(false)

  function clearAuthState(status = 'unauthenticated') {
    isAuthenticated.value = false
    account.value = null
    sessionStatus.value = status
  }

  async function initAuth() {
    captchaLoading.value = true
    error.value = null
    try {
      const data = await initPortalAuth()
      challengeId.value = data.challenge_id
      captchaImage.value = data.captcha_image
    } catch (err) {
      error.value = err.message
      challengeId.value = null
      captchaImage.value = null
    } finally {
      captchaLoading.value = false
    }
  }

  async function refreshCaptcha() {
    if (!challengeId.value) {
      await initAuth()
      return
    }
    captchaLoading.value = true
    error.value = null
    try {
      const data = await refreshPortalCaptcha(challengeId.value)
      captchaImage.value = data.captcha_image
    } catch (err) {
      if (err.code === 'CHALLENGE_EXPIRED' || err.code === 'CHALLENGE_COOKIE_MISSING') {
        await initAuth()
      } else {
        error.value = err.message
      }
    } finally {
      captchaLoading.value = false
    }
  }

  async function login({ username, password, captcha }) {
    if (!challengeId.value) {
      error.value = 'CAPTCHA session is not ready. Refreshing...'
      await initAuth()
      return false
    }

    loading.value = true
    error.value = null
    try {
      const data = await loginWithPortal({
        challengeId: challengeId.value,
        username,
        password,
        captcha,
      })
      isAuthenticated.value = Boolean(data.authenticated)
      account.value = data.account || null
      sessionStatus.value = data.session_status || 'active'
      challengeId.value = null
      captchaImage.value = null
      initialized.value = true
      return true
    } catch (err) {
      error.value = err.message
      if (err.details?.captcha_image) {
        captchaImage.value = err.details.captcha_image
      } else if (err.code === 'CHALLENGE_EXPIRED' || err.code === 'CHALLENGE_COOKIE_MISSING') {
        const previousError = err.message
        await initAuth()
        error.value = previousError
      }
      return false
    } finally {
      loading.value = false
    }
  }

  async function checkSession() {
    try {
      const data = await fetchPortalSession()
      isAuthenticated.value = Boolean(data.authenticated)
      account.value = data.account || null
      sessionStatus.value = data.session_status || 'unauthenticated'
    } catch {
      clearAuthState('unauthenticated')
    } finally {
      initialized.value = true
    }
    return isAuthenticated.value
  }

  async function logout() {
    loading.value = true
    try {
      await logoutPortalSession()
    } catch {
      // Clear local auth state even if server session already expired
    } finally {
      clearAuthState('logged_out')
      challengeId.value = null
      captchaImage.value = null
      error.value = null
      loading.value = false
    }
  }

  return {
    isAuthenticated,
    account,
    challengeId,
    captchaImage,
    sessionStatus,
    loading,
    captchaLoading,
    error,
    initialized,
    clearAuthState,
    initAuth,
    refreshCaptcha,
    login,
    checkSession,
    logout,
  }
})

