<script setup lang="ts">
import { ref, computed, onMounted, h } from 'vue'
import type { UploadCustomRequestOptions, UploadFileInfo } from 'naive-ui'
import { useMessage, useDialog } from 'naive-ui'
import { useUserStore } from '@/stores/user'
import { updateProfile, changePassword, uploadAvatar, checkUsername } from '@/api/profile'
import type { UserInfoData } from '@/api/auth'

const userStore = useUserStore()
const message = useMessage()
const dialog = useDialog()

// 表单状态
const profileForm = ref({
  username: '',
  displayName: ''
})
const passwordForm = ref({
  oldPassword: '',
  newPassword: ''
})

// UI 状态
const savingProfile = ref(false)
const savingPassword = ref(false)
const uploading = ref(false)
const fileList = ref<UploadFileInfo[]>([])
const usernameError = ref('')
const checkingUsername = ref(false)
const originalUsername = ref('')

const avatarPreview = computed(() => userStore.userInfo?.avatarUrl || '')

function buildUserInfo(data: UserInfoData) {
  return {
    id: data.id,
    username: data.username,
    displayName: data.display_name,
    role: data.role,
    isActive: data.is_active,
    avatarUrl: data.avatar_url
  }
}

function extractError(err: unknown, fallback: string) {
  const res = err as { response?: { data?: { message?: string; detail?: string } } }
  return res.response?.data?.message || res.response?.data?.detail || fallback
}

async function loadUserInfo() {
  try {
    const info = await userStore.fetchUserInfo()
    if (info) {
      profileForm.value.username = info.username
      profileForm.value.displayName = info.displayName
      originalUsername.value = info.username
    }
  } catch (error) {
    message.error(extractError(error, '加载用户信息失败'))
  }
}

async function validateUsername() {
  const username = profileForm.value.username.trim()
  if (!username || username === originalUsername.value) {
    usernameError.value = ''
    return true
  }
  if (username.length < 3) {
    usernameError.value = '用户名至少3个字符'
    return false
  }
  checkingUsername.value = true
  try {
    const res = await checkUsername(username)
    if (!res.data.data.available) {
      usernameError.value = '用户名已存在'
      return false
    }
    usernameError.value = ''
    return true
  } catch {
    usernameError.value = '校验失败'
    return false
  } finally {
    checkingUsername.value = false
  }
}

async function handleSaveProfile() {
  if (!profileForm.value.username.trim()) {
    message.warning('用户名不能为空')
    return
  }
  if (!profileForm.value.displayName.trim()) {
    message.warning('显示名称不能为空')
    return
  }
  if (usernameError.value) {
    message.warning(usernameError.value)
    return
  }
  if (!(await validateUsername())) {
    return
  }
  savingProfile.value = true
  try {
    const res = await updateProfile({
      username: profileForm.value.username.trim(),
      display_name: profileForm.value.displayName.trim()
    })
    const info = buildUserInfo(res.data.data)
    userStore.setUserInfo(info)
    originalUsername.value = info.username
    message.success('个人信息已更新')
  } catch (error) {
    message.error(extractError(error, '更新失败'))
  } finally {
    savingProfile.value = false
  }
}

async function handleChangePassword() {
  if (!passwordForm.value.oldPassword) {
    message.warning('请输入旧密码')
    return
  }
  if (!passwordForm.value.newPassword || passwordForm.value.newPassword.length < 6) {
    message.warning('新密码至少6位')
    return
  }

  savingPassword.value = true
  try {
    await changePassword({
      old_password: passwordForm.value.oldPassword,
      new_password: passwordForm.value.newPassword
    })
    message.success('密码修改成功')
    passwordForm.value.oldPassword = ''
    passwordForm.value.newPassword = ''
  } catch (error) {
    message.error(extractError(error, '修改密码失败'))
  } finally {
    savingPassword.value = false
  }
}

const handleCustomUpload = async (options: UploadCustomRequestOptions) => {
  const raw = options.file.file
  if (!raw) {
    options.onError?.()
    return
  }

  if (!['image/png', 'image/jpeg'].includes(raw.type)) {
    message.error('仅支持 JPG 或 PNG 图片')
    options.onError?.()
    return
  }

  if (raw.size > 2 * 1024 * 1024) {
    message.error('头像大小不能超过 2MB')
    options.onError?.()
    return
  }

  uploading.value = true
  try {
    const res = await uploadAvatar(raw)
    const url = res.data.data.avatar_url
    if (userStore.userInfo) {
      userStore.setUserInfo({ ...userStore.userInfo, avatarUrl: url })
    }
    message.success('头像上传成功')
    fileList.value = []
    options.onFinish?.()
  } catch (error) {
    message.error(extractError(error, '头像上传失败'))
    options.onError?.()
  } finally {
    uploading.value = false
  }
}

const handlePreview = () => {
  const url = avatarPreview.value
  if (!url) {
    message.info('还没有上传头像')
    return
  }
  dialog.info({
    title: '头像预览',
    content: () =>
      h('img', {
        src: url,
        alt: 'avatar',
        style: 'width: 120px; height: 120px; border-radius: 8px;'
      })
  })
}

onMounted(() => {
  loadUserInfo()
})
</script>

<template>
  <div class="settings-page">
    <div class="settings-content">
      <div class="header-bar">
        <n-button text @click="$router.back()">
          <template #icon>
            <n-icon>
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
                <path fill="currentColor" d="M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z" />
              </svg>
            </n-icon>
          </template>
          返回
        </n-button>
        <h2 class="page-title">个人设置</h2>
      </div>
      <n-space vertical size="large">
        <n-card title="头像设置" class="card">
          <div class="avatar-section">
            <div class="avatar-preview" @click="handlePreview">
              <n-avatar
                :size="80"
                round
                :src="avatarPreview || undefined"
              >
                {{ userStore.userInfo?.displayName?.charAt(0) || 'U' }}
              </n-avatar>
              <span class="avatar-tip">点击预览</span>
            </div>
            <n-upload
              :default-upload="false"
              :max="1"
              v-model:file-list="fileList"
              :custom-request="handleCustomUpload"
              accept=".jpg,.jpeg,.png"
            >
              <n-button type="primary" :loading="uploading">上传新头像</n-button>
            </n-upload>
            <div class="hint hint-wide">支持 JPG/PNG，大小不超过 2MB</div>
          </div>
        </n-card>

      <n-card title="基础信息" class="card">
        <n-form label-width="80" label-placement="left">
          <n-form-item label="用户名" :validation-status="usernameError ? 'error' : undefined" :feedback="usernameError">
            <n-input v-model:value="profileForm.username" placeholder="请输入用户名" maxlength="50" :loading="checkingUsername" @blur="validateUsername" />
          </n-form-item>
          <n-form-item label="显示名称">
            <n-input v-model:value="profileForm.displayName" placeholder="请输入显示名称" />
          </n-form-item>
          <n-form-item>
            <n-button type="primary" :loading="savingProfile" @click="handleSaveProfile">
              保存
            </n-button>
          </n-form-item>
        </n-form>
      </n-card>

      <n-card title="修改密码" class="card">
        <n-form label-width="80" label-placement="left">
          <n-form-item label="旧密码">
            <n-input
              v-model:value="passwordForm.oldPassword"
              type="password"
              show-password-on="mousedown"
              placeholder="请输入旧密码"
            />
          </n-form-item>
          <n-form-item label="新密码">
            <n-input
              v-model:value="passwordForm.newPassword"
              type="password"
              show-password-on="mousedown"
              placeholder="请输入新密码"
            />
          </n-form-item>
          <n-form-item>
            <n-button type="primary" :loading="savingPassword" @click="handleChangePassword">
              保存
            </n-button>
          </n-form-item>
        </n-form>
      </n-card>
      </n-space>
    </div>
  </div>
</template>

<style scoped>
.settings-page {
  width: 100%;
  min-height: 100%;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.settings-content {
  width: 100%;
  max-width: 500px;
  min-width: 500px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.header-bar {
  display: flex;
  align-items: center;
  gap: 12px;
}

.page-title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
}

.card {
  width: 100%;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

.avatar-section {
  display: flex;
  align-items: center;
  gap: 16px;
}

.avatar-preview {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  cursor: pointer;
}

.avatar-tip {
  font-size: 12px;
  color: #888;
}

.hint {
  font-size: 12px;
  color: #999;
}

.hint-wide {
  min-width: 200px;
}
</style>
