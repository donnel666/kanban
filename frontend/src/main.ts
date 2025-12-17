import { createApp } from 'vue'
import naive from 'naive-ui'
import App from './App.vue'
import router from './router'
import pinia from './stores'
import { vPermission } from './directives/permission'
import './style.css'

const app = createApp(App)

app.use(naive)
app.use(router)
app.use(pinia)

// 注册权限指令
app.directive('permission', vPermission)

app.mount('#app')
