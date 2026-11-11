import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import App from './App.vue'
import router from './router'
import './styles/tokens.css'
import './styles/global.css'
import './styles/ui-standard.css'

// Compatibility bridge for migrated Vue CLI pages that read build-time env values.
const runtimeGlobal = globalThis as any
runtimeGlobal.process ??= { env: {} }

createApp(App).use(ElementPlus).use(router).mount('#app')
