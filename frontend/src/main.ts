/** Vue 应用入口 */
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'

// GeoScene Maps SDK for JavaScript 主题样式
import '@geoscene/core/assets/geoscene/themes/light/main.css'
import './assets/global.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
