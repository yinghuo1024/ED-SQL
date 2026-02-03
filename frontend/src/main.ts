import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import router from './router'
import App from './App.vue'
import './style.css'

const app = createApp(App)
const pinia = createPinia()

// 注册所有 Element Plus 图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

// 在开发环境中打印可用图标（用于调试）
if (import.meta.env.DEV) {
  const iconNames = Object.keys(ElementPlusIconsVue).sort()
  console.log('已注册的 Element Plus 图标数量:', iconNames.length)
  console.log('常用图标:', ['House', 'Connection', 'Collection', 'Document', 'Setting', 'User', 'TrendCharts', 'DataAnalysis'].filter(name => iconNames.includes(name)))
}

app.use(pinia)
app.use(ElementPlus)
app.use(router)
app.mount('#app')

