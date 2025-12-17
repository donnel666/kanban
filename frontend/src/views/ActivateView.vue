<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage } from 'naive-ui'
import { activateSystem } from '@/api/system'
import { useUserStore } from '@/stores/user'
import { useSystemStore } from '@/stores/system'
import { getCurrentUser } from '@/api/auth'

const router = useRouter()
const message = useMessage()
const userStore = useUserStore()
const systemStore = useSystemStore()

const formData = ref({
  username: '',
  password: '',
  confirmPassword: '',
  display_name: ''
})
const loading = ref(false)

async function handleActivate() {
  if (!formData.value.username) {
    message.warning('请输入管理员用户名')
    return
  }
  if (formData.value.username.length < 3) {
    message.warning('用户名长度至少3个字符')
    return
  }
  if (!formData.value.password) {
    message.warning('请输入密码')
    return
  }
  if (formData.value.password.length < 6) {
    message.warning('密码长度至少6个字符')
    return
  }
  if (formData.value.password !== formData.value.confirmPassword) {
    message.warning('两次输入的密码不一致')
    return
  }
  if (!formData.value.display_name) {
    message.warning('请输入显示名称')
    return
  }

  loading.value = true
  try {
    // 激活系统并获取Token
    const activateRes = await activateSystem({
      username: formData.value.username,
      password: formData.value.password,
      display_name: formData.value.display_name
    })
    userStore.setToken(
      activateRes.data.data.access_token,
      activateRes.data.data.expires_at
    )
    systemStore.setActivated(true)

    // 获取用户信息
    const userRes = await getCurrentUser()
    const userData = userRes.data.data
    userStore.setUserInfo({
      id: userData.id,
      username: userData.username,
      displayName: userData.display_name,
      role: userData.role,
      isActive: userData.is_active,
      avatarUrl: userData.avatar_url
    })

    message.success('系统激活成功')
    router.push('/')
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } }; message?: string }
    const msg = err.response?.data?.detail || err.message || '激活失败'
    message.error(msg)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="activate-container">
    <!-- 左侧品牌区域 -->
    <div class="brand-section">
      <div class="brand-content">
        <div class="brand-logo">
          <n-icon size="80" color="#fff">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
              <path d="M3 3h8v8H3V3zm2 2v4h4V5H5zm8-2h8v8h-8V3zm2 2v4h4V5h-4zM3 13h8v8H3v-8zm2 2v4h4v-4H5zm13 0v6h2v-6h-2zm-4-2h8v2h-8v-2zm0 4h8v2h-8v-2zm0 4h8v2h-8v-2z"/>
            </svg>
          </n-icon>
        </div>
        <h1 class="brand-title">Kanban 看板</h1>
        <p class="brand-subtitle">企业级任务管理系统</p>
        <div class="brand-features">
          <div class="feature-item">
            <n-icon size="20" color="rgba(255,255,255,0.8)">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z"/>
              </svg>
            </n-icon>
            <span>可视化任务管理</span>
          </div>
          <div class="feature-item">
            <n-icon size="20" color="rgba(255,255,255,0.8)">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z"/>
              </svg>
            </n-icon>
            <span>团队协作高效</span>
          </div>
          <div class="feature-item">
            <n-icon size="20" color="rgba(255,255,255,0.8)">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                <path d="M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z"/>
              </svg>
            </n-icon>
            <span>拖拽式任务排序</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 右侧激活区域 -->
    <div class="activate-section">
      <div class="activate-card">
        <h2 class="activate-title">系统激活</h2>
        <p class="activate-subtitle">首次使用，请设置管理员账号</p>

        <n-form class="activate-form">
          <n-form-item label="管理员用户名">
            <n-input
              v-model:value="formData.username"
              placeholder="请输入用户名（至少3个字符）"
              size="large"
              @keyup.enter="handleActivate"
            >
              <template #prefix>
                <n-icon>
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/>
                  </svg>
                </n-icon>
              </template>
            </n-input>
          </n-form-item>
          <n-form-item label="密码">
            <n-input
              v-model:value="formData.password"
              type="password"
              placeholder="请输入密码（至少6个字符）"
              size="large"
              show-password-on="click"
              @keyup.enter="handleActivate"
            >
              <template #prefix>
                <n-icon>
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M18 8h-1V6c0-2.76-2.24-5-5-5S7 3.24 7 6v2H6c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V10c0-1.1-.9-2-2-2zm-6 9c-1.1 0-2-.9-2-2s.9-2 2-2 2 .9 2 2-.9 2-2 2zm3.1-9H8.9V6c0-1.71 1.39-3.1 3.1-3.1 1.71 0 3.1 1.39 3.1 3.1v2z"/>
                  </svg>
                </n-icon>
              </template>
            </n-input>
          </n-form-item>
          <n-form-item label="确认密码">
            <n-input
              v-model:value="formData.confirmPassword"
              type="password"
              placeholder="请再次输入密码"
              size="large"
              show-password-on="click"
              @keyup.enter="handleActivate"
            >
              <template #prefix>
                <n-icon>
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M18 8h-1V6c0-2.76-2.24-5-5-5S7 3.24 7 6v2H6c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V10c0-1.1-.9-2-2-2zm-6 9c-1.1 0-2-.9-2-2s.9-2 2-2 2 .9 2 2-.9 2-2 2zm3.1-9H8.9V6c0-1.71 1.39-3.1 3.1-3.1 1.71 0 3.1 1.39 3.1 3.1v2z"/>
                  </svg>
                </n-icon>
              </template>
            </n-input>
          </n-form-item>
          <n-form-item label="显示名称">
            <n-input
              v-model:value="formData.display_name"
              placeholder="请输入显示名称"
              size="large"
              @keyup.enter="handleActivate"
            >
              <template #prefix>
                <n-icon>
                  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 3c1.66 0 3 1.34 3 3s-1.34 3-3 3-3-1.34-3-3 1.34-3 3-3zm0 14.2c-2.5 0-4.71-1.28-6-3.22.03-1.99 4-3.08 6-3.08 1.99 0 5.97 1.09 6 3.08-1.29 1.94-3.5 3.22-6 3.22z"/>
                  </svg>
                </n-icon>
              </template>
            </n-input>
          </n-form-item>
          <n-button
            type="primary"
            block
            size="large"
            :loading="loading"
            @click="handleActivate"
          >
            激活系统
          </n-button>
        </n-form>

        <div class="activate-footer">
          <a href="https://github.com/donnel666/kanban" target="_blank" class="github-link">
            <span class="copyright">© 2025 Kanban</span>
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z"/></svg>
          </a>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.activate-container {
  width: 100%;
  height: 100vh;
  display: flex;
  overflow: hidden;
}

/* 左侧品牌区域 */
.brand-section {
  flex: 1;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 60px;
}

.brand-content {
  max-width: 480px;
  color: #fff;
}

.brand-logo {
  margin-bottom: 24px;
}

.brand-title {
  font-size: 42px;
  font-weight: 700;
  margin: 0 0 12px 0;
}

.brand-subtitle {
  font-size: 18px;
  opacity: 0.9;
  margin: 0 0 48px 0;
}

.brand-features {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.feature-item {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 16px;
  opacity: 0.9;
}

/* 右侧激活区域 */
.activate-section {
  width: 560px;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 60px;
}

.activate-card {
  width: 100%;
  max-width: 400px;
}

.activate-title {
  font-size: 28px;
  font-weight: 600;
  color: #333;
  margin: 0 0 8px 0;
}

.activate-subtitle {
  font-size: 14px;
  color: #999;
  margin: 0 0 40px 0;
}

.activate-form {
  margin-bottom: 32px;
}

.activate-footer {
  text-align: center;
  padding-top: 24px;
  border-top: 1px solid #eee;
}

.copyright {
  font-size: 12px;
  color: #999;
}

.github-link {
  color: #999;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: color 0.2s;
}

.github-link:hover {
  color: #333;
}
</style>
