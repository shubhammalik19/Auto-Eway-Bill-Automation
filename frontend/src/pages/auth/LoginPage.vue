<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AuthLayout from '@/layouts/AuthLayout.vue'
import { useAuthStore } from '@/stores/authStore'
import { fetchDevDefaults } from '@/services/authService'

const router = useRouter()
const authStore = useAuthStore()

const form = reactive({
  username: '',
  password: '',
  captcha: '',
})

const showPassword = ref(false)
const validationError = ref('')

onMounted(async () => {
  fetchDevDefaults()
    .then((defaults) => {
      if (!form.username && defaults?.user_name) form.username = defaults.user_name
      if (!form.password && defaults?.password) form.password = defaults.password
    })
    .catch(() => {})

  await authStore.initAuth()
})

async function handleRefreshCaptcha() {
  form.captcha = ''
  validationError.value = ''
  await authStore.refreshCaptcha()
}

async function handleSubmit() {
  validationError.value = ''
  if (!form.username.trim()) {
    validationError.value = 'Please enter your E-Way Bill portal username.'
    return
  }
  if (!form.password) {
    validationError.value = 'Please enter your portal password.'
    return
  }
  if (!form.captcha.trim()) {
    validationError.value = 'Please enter the CAPTCHA characters.'
    return
  }

  const ok = await authStore.login({
    username: form.username.trim(),
    password: form.password,
    captcha: form.captcha.trim(),
  })

  if (ok) {
    form.password = ''
    form.captcha = ''
    await router.push({ name: 'dashboard' })
  } else {
    form.captcha = ''
  }
}
</script>

<template>
  <AuthLayout>
    <div class="login-shell">
      <section class="login-brand-pane">
        <div class="brand-badge">
          <span class="brand-mark">EW</span>
          <div>
            <div class="brand-name">EWayBill AutoExtend</div>
            <div class="brand-sub">Enterprise GST Automation</div>
          </div>
        </div>
        <h2>Secure GST E-Way Bill Portal Workspace</h2>
        <p class="brand-copy">
          Authenticate directly against the official GST E-Way Bill portal with manual CAPTCHA verification and isolated Playwright browser sessions.
        </p>
        <ul class="feature-list">
          <li><UIcon name="i-lucide-check-circle" /> Bulk E-Way Bill Extension &amp; Part-B Updates</li>
          <li><UIcon name="i-lucide-check-circle" /> Consolidated EWB Generation &amp; Sync</li>
          <li><UIcon name="i-lucide-check-circle" /> Assigned All-States 5-Day Batch Sync</li>
        </ul>
      </section>

      <section class="login-form-pane app-card">
        <div class="form-head">
          <h1>Sign in to GST Portal</h1>
          <p class="text-muted">Credentials are never stored in browser storage.</p>
        </div>

        <UAlert v-if="validationError || authStore.error" color="error" variant="subtle" :description="validationError || authStore.error" />

        <form class="login-form" @submit.prevent="handleSubmit">
          <label class="field">
            <span>Portal Username</span>
            <UInput v-model="form.username" size="sm" placeholder="Enter GST portal username" autocomplete="username" />
          </label>

          <label class="field">
            <span>Portal Password</span>
            <UInput
              v-model="form.password"
              :type="showPassword ? 'text' : 'password'"
              size="sm"
              placeholder="Enter password"
            >
              <template #trailing>
                <UButton
                  :icon="showPassword ? 'i-lucide-eye-off' : 'i-lucide-eye'"
                  variant="ghost"
                  color="neutral"
                  size="xs"
                  @click="showPassword = !showPassword"
                />
              </template>
            </UInput>
          </label>

          <div class="field">
            <span>Portal CAPTCHA</span>
            <div class="captcha-row">
              <div class="captcha-box">
                <USkeleton v-if="authStore.captchaLoading" class="h-10 w-36" />
                <img v-else-if="authStore.captchaImage" :src="authStore.captchaImage" alt="Portal CAPTCHA" />
                <span v-else class="text-muted">Unavailable</span>
              </div>
              <UButton icon="i-lucide-refresh-cw" label="Refresh" size="sm" variant="outline" color="neutral" :loading="authStore.captchaLoading" @click="handleRefreshCaptcha" />
            </div>
            <UInput v-model="form.captcha" size="sm" class="mono" placeholder="Enter CAPTCHA text" autocomplete="off" />
          </div>

          <UButton type="submit" label="Sign In to Portal" icon="i-lucide-log-in" block :loading="authStore.loading" />
        </form>
      </section>
    </div>
  </AuthLayout>
</template>

<style scoped>
.login-shell {
  width: 100%;
  max-width: 880px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1.5rem;
  align-items: stretch;
}

.login-brand-pane {
  background: var(--color-sidebar);
  color: #f8fafc;
  border-radius: var(--radius-lg);
  padding: 2rem;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 1rem;
}

.brand-badge {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.brand-mark {
  width: 38px;
  height: 38px;
  border-radius: 8px;
  background: var(--color-primary);
  display: grid;
  place-items: center;
  font-weight: 700;
}

.brand-name { font-weight: 700; font-size: 1rem; }
.brand-sub { font-size: 0.75rem; color: #94a3b8; }
.brand-copy { font-size: 0.85rem; color: #cbd5e1; }

.feature-list {
  list-style: none;
  padding: 0;
  margin: 0.5rem 0 0;
  display: grid;
  gap: 0.55rem;
  font-size: 0.84rem;
  color: #e2e8f0;
}

.feature-list li {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.login-form-pane {
  padding: 2rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  justify-content: center;
}

.form-head h1 { font-size: 1.2rem; font-weight: 700; }

.login-form {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  font-size: 0.82rem;
  font-weight: 600;
}

.captcha-row {
  display: flex;
  align-items: center;
  gap: 0.65rem;
}

.captcha-box {
  height: 44px;
  min-width: 140px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  display: grid;
  place-items: center;
  background: #ffffff;
  overflow: hidden;
}

.captcha-box img {
  height: 42px;
  object-fit: contain;
}

@media (max-width: 768px) {
  .login-shell {
    grid-template-columns: 1fr;
  }
}
</style>
