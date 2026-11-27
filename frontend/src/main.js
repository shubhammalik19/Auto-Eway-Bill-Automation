import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ui from '@nuxt/ui/vue-plugin'
import '@vueform/multiselect/themes/default.css'
import './styles/tokens.css'
import './styles/global.css'
import './styles/utilities.css'
import App from './App.vue'
import router from './router'
import { setUnauthorizedHandler } from './services/api'
import { useAuthStore } from './stores/authStore'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)
app.use(ui)

setUnauthorizedHandler(() => {
  const authStore = useAuthStore(pinia)
  authStore.clearAuthState('expired')
  if (router.currentRoute.value.name !== 'login') {
    router.push({ name: 'login' })
  }
})

app.mount('#app')
