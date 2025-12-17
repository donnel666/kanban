<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage } from 'naive-ui'
import { login, getCurrentUser } from '@/api/auth'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const message = useMessage()
const userStore = useUserStore()

const formData = ref({
  username: '',
  password: ''
})
const loading = ref(false)
const rememberMe = ref(false)
const rememberPassword = ref(false)

const REMEMBER_CREDENTIAL_KEY = 'kb_remember_credentials'
const REMEMBER_ME_FLAG_KEY = 'kb_remember_me'
const REMEMBER_SECRET = 'kb-remember-secret'

const encoder = new TextEncoder()
const decoder = new TextDecoder()

function arrayBufferToBase64(buffer: ArrayBuffer | Uint8Array): string {
  const bytes = buffer instanceof ArrayBuffer ? new Uint8Array(buffer) : buffer
  let binary = ''
  bytes.forEach((b) => {
    binary += String.fromCharCode(b)
  })
  return btoa(binary)
}

function base64ToUint8Array(base64: string): Uint8Array {
  const binary = atob(base64)
  const len = binary.length
  const bytes = new Uint8Array(len)
  for (let i = 0; i < len; i += 1) {
    bytes[i] = binary.charCodeAt(i)
  }
  return bytes
}

function isCryptoAvailable() {
  return typeof crypto !== 'undefined' && !!crypto.subtle
}

async function getCryptoKey() {
  const rawKey = encoder.encode(REMEMBER_SECRET.padEnd(32, '0')).slice(0, 32)
  return crypto.subtle.importKey('raw', rawKey, 'AES-GCM', false, ['encrypt', 'decrypt'])
}

function simpleObfuscate(text: string): string {
  const key = REMEMBER_SECRET
  const chars = text.split('').map((c, idx) => {
    const code = c.charCodeAt(0) ^ key.charCodeAt(idx % key.length)
    return String.fromCharCode(code)
  })
  return btoa(chars.join(''))
}

function simpleDeobfuscate(payload: string): string | null {
  try {
    const decoded = atob(payload)
    const key = REMEMBER_SECRET
    const chars = decoded.split('').map((c, idx) => {
      const code = c.charCodeAt(0) ^ key.charCodeAt(idx % key.length)
      return String.fromCharCode(code)
    })
    return chars.join('')
  } catch (error) {
    console.error('简易解密失败', error)
    return null
  }
}

async function encryptCredentials(username: string, password: string): Promise<string | null> {
  try {
    const plain = JSON.stringify({ username, password })
    if (isCryptoAvailable()) {
      const key = await getCryptoKey()
      const iv = crypto.getRandomValues(new Uint8Array(12))
      const data = encoder.encode(plain)
      const cipher = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, data)
      return `${arrayBufferToBase64(iv)}:${arrayBufferToBase64(cipher)}`
    }
    return simpleObfuscate(plain)
  } catch (error) {
    console.error('加密凭证失败', error)
    try {
      return simpleObfuscate(JSON.stringify({ username, password }))
    } catch {
      return null
    }
  }
}

async function decryptCredentials(payload: string): Promise<{ username: string; password: string } | null> {
  try {
    if (payload.includes(':') && isCryptoAvailable()) {
      const [ivBase64, cipherBase64] = payload.split(':')
      if (!ivBase64 || !cipherBase64) return null
      const key = await getCryptoKey()
      const iv = base64ToUint8Array(ivBase64)
      const cipher = base64ToUint8Array(cipherBase64)
      const plainBuffer = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: iv as BufferSource }, key, cipher as BufferSource)
      const plainText = decoder.decode(plainBuffer)
      return JSON.parse(plainText) as { username: string; password: string }
    }
    const simplePlain = simpleDeobfuscate(payload)
    if (!simplePlain) return null
    return JSON.parse(simplePlain) as { username: string; password: string }
  } catch (error) {
    console.error('解密凭证失败', error)
    return null
  }
}

function clearRememberedCredentials() {
  localStorage.removeItem(REMEMBER_CREDENTIAL_KEY)
}

async function loadRememberedCredentials() {
  const savedPayload = localStorage.getItem(REMEMBER_CREDENTIAL_KEY)
  const savedRememberFlag = localStorage.getItem(REMEMBER_ME_FLAG_KEY) === 'true'
  rememberMe.value = savedRememberFlag
  if (!savedPayload) return
  const creds = await decryptCredentials(savedPayload)
  if (creds) {
    formData.value.username = creds.username
    formData.value.password = creds.password
    rememberPassword.value = true
  }
}

async function handleLogin() {
  if (!formData.value.username || !formData.value.password) {
    message.warning('请输入用户名和密码')
    return
  }

  loading.value = true
  try {
    // 登录获取Token
    const loginRes = await login({
      ...formData.value,
      remember_me: rememberMe.value
    })
    const tokenPayload = loginRes.data.data
    userStore.setToken(tokenPayload.access_token, tokenPayload.expires_at)
    localStorage.setItem(REMEMBER_ME_FLAG_KEY, rememberMe.value ? 'true' : 'false')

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

    if (rememberPassword.value) {
      const encrypted = await encryptCredentials(formData.value.username, formData.value.password)
      if (encrypted) {
        localStorage.setItem(REMEMBER_CREDENTIAL_KEY, encrypted)
      }
    } else {
      clearRememberedCredentials()
    }

    message.success('登录成功')
    router.push('/')
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } }; message?: string }
    const msg = err.response?.data?.detail || err.message || '登录失败'
    message.error(msg)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadRememberedCredentials()
})
</script>

<template>
  <div class="login-container">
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

    <!-- 右侧登录区域 -->
    <div class="login-section">
      <div class="login-card">
        <h2 class="login-title">欢迎登录</h2>
        <p class="login-subtitle">请输入您的账号信息</p>

        <n-form class="login-form">
          <n-form-item label="用户名">
            <n-input
              v-model:value="formData.username"
              placeholder="请输入用户名"
              size="large"
              @keyup.enter="handleLogin"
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
              placeholder="请输入密码"
              size="large"
              show-password-on="click"
              @keyup.enter="handleLogin"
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
          <div class="login-options">
            <n-checkbox v-model:checked="rememberMe">保持登录</n-checkbox>
            <n-checkbox v-model:checked="rememberPassword">记住密码</n-checkbox>
          </div>
          <n-button
            type="primary"
            block
            size="large"
            :loading="loading"
            @click="handleLogin"
          >
            登录
          </n-button>
        </n-form>

        <div class="login-footer">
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
.login-container {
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

/* 右侧登录区域 */
.login-section {
  width: 560px;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 60px;
}

.login-card {
  width: 100%;
  max-width: 400px;
}

.login-title {
  font-size: 28px;
  font-weight: 600;
  color: #333;
  margin: 0 0 8px 0;
}

.login-subtitle {
  font-size: 14px;
  color: #999;
  margin: 0 0 40px 0;
}

.login-form {
  margin-bottom: 32px;
}

.login-options {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  color: #555;
}

.login-footer {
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
