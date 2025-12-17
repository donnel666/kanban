<script setup lang="ts">
import { onMounted, computed, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { useBoardStore } from '@/stores/board'
import { useTeamStore } from '@/stores/team'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const boardStore = useBoardStore()
const teamStore = useTeamStore()

// 当前菜单
const currentMenu = computed(() => {
  if (route.path.startsWith('/boards')) return 'boards'
  if (route.path.startsWith('/teams')) return 'teams'
  if (route.path.startsWith('/users')) return 'users'
  if (route.path.startsWith('/system-logs')) return 'system-logs'
  if (route.path.startsWith('/trash')) return 'trash'
  return 'boards'
})

// 是否是看板视图（全屏无padding）
const isKanbanView = computed(() => {
  return route.path.includes('/kanban')
})

// 菜单选项（动态，管理员可见用户管理）
const menuOptions = computed(() => {
  const options = [
    { label: '看板', key: 'boards' },
    { label: '我的团队', key: 'teams' }
  ]
  // 管理员显示用户管理、系统日志和回收站菜单
  if (userStore.isAdmin) {
    options.push({ label: '用户管理', key: 'users' })
    options.push({ label: '系统日志', key: 'system-logs' })
    options.push({ label: '回收站', key: 'trash' })
  }
  return options
})

// 菜单点击
function handleMenuSelect(key: string) {
  if (key === 'boards') {
    router.push(boardStore.lastBoardRoute || '/boards')
  } else if (key === 'teams') {
    router.push(teamStore.lastTeamRoute || '/teams')
  } else if (key === 'users') router.push('/users')
  else if (key === 'system-logs') router.push('/system-logs')
  else if (key === 'trash') router.push('/trash')
}

// 监听路由变化，保存最后访问的看板/团队路由
watch(() => route.fullPath, (path) => {
  if (path.startsWith('/boards')) {
    boardStore.setLastBoardRoute(path)
  } else if (path.startsWith('/teams')) {
    teamStore.setLastTeamRoute(path)
  }
}, { immediate: true })

// 用户下拉菜单选项
const userMenuOptions = [
  { label: '个人设置', key: 'settings' },
  { type: 'divider', key: 'd1' },
  { label: '退出登录', key: 'logout' }
]

// 用户菜单点击
function handleUserMenuSelect(key: string) {
  if (key === 'logout') {
    handleLogout()
  } else if (key === 'settings') {
    router.push('/settings')
  }
}

// 初始化用户信息
async function initUserInfo() {
  if (userStore.getToken() && !userStore.userInfo) {
    // 使用 fetchUserInfo 确保权限数据也被加载
    const info = await userStore.fetchUserInfo()
    if (!info) {
      // Token无效，清除并跳转登录页
      userStore.logout()
      router.push('/login')
    }
  }
}

// 登出
function handleLogout() {
  userStore.logout()
  router.push('/login')
}

onMounted(() => {
  initUserInfo()
})
</script>

<template>
  <n-layout class="layout" position="absolute">
    <n-layout-header bordered class="header" position="absolute">
      <div class="header-left">
        <div class="logo" @click="router.push('/boards')" role="button" tabindex="0">
          <img src="/kanban.svg" alt="看板" class="logo-icon" />
          <span class="logo-text">Kanban</span>
        </div>
        <n-divider vertical />
        <n-menu
          mode="horizontal"
          :value="currentMenu"
          :options="menuOptions"
          class="nav-menu"
          @update:value="handleMenuSelect"
        />
      </div>
      <div class="header-right">
        <n-dropdown :options="userMenuOptions" @select="handleUserMenuSelect">
          <div class="user-avatar">
            <n-avatar
              :size="32"
              round
              :src="userStore.userInfo?.avatarUrl || undefined"
            >
              {{ userStore.userInfo?.displayName?.charAt(0) || 'U' }}
            </n-avatar>
            <span class="user-name">{{ userStore.userInfo?.displayName }}</span>
            <n-icon size="14"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="currentColor" d="M7 10l5 5 5-5z"/></svg></n-icon>
          </div>
        </n-dropdown>
      </div>
    </n-layout-header>
    <n-layout-content class="content">
      <div class="content-wrapper" :class="{ 'no-padding': isKanbanView }">
        <slot />
      </div>
    </n-layout-content>
  </n-layout>
</template>

<style scoped>
.layout {
  min-height: 100vh;
  background: #f5f7fa;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  height: 56px;
  background: #fff;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 18px;
  font-weight: 600;
  color: #18a058;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 6px;
  transition: background 0.2s;
}

.logo:hover {
  background: #f0f9f4;
}

.logo-icon {
  width: 24px;
  height: 24px;
}

.logo-text {
  letter-spacing: 1px;
}

.nav-menu {
  border-bottom: none;
}

.nav-menu :deep(.n-menu-item) {
  height: 56px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.user-avatar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 8px;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.2s;
}

.user-avatar:hover {
  background: #f5f5f5;
}

.user-name {
  font-size: 14px;
  color: #333;
  max-width: 100px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.content {
  margin-top: 56px;
  min-height: calc(100vh - 56px);
  background: #f5f7fa;
}

.content-wrapper {
  width: 100%;
  padding: 24px;
}

.content-wrapper.no-padding {
  padding: 0;
  height: calc(100vh - 56px);
}
</style>
