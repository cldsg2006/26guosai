import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import { createPinia } from 'pinia' // 【新增1】

const app = createApp(App)
const pinia = createPinia() // 【新增2】

app.use(pinia) // 【新增3】
app.use(ElementPlus)
app.mount('#app')