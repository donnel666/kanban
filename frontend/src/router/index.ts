import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useSystemStore } from '@/stores/system'
import { useUserStore } from '@/stores/user'

// 扩展路由元信息类型
declare module 'vue-router' {
  interface RouteMeta {
    title?: string
    requiresAuth?: boolean
    requiresAdmin?: boolean
  }
}

const routes: RouteRecordRaw[] = [
  {
    path: '/activate',
    name: 'Activate',
    component: () => import('@/views/ActivateView.vue'),
    meta: { title: '系统激活', requiresAuth: false }
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: { title: '登录', requiresAuth: false }
  },
  {
    path: '/',
    redirect: '/boards'
  },
  {
    path: '/boards',
    name: 'Boards',
    component: () => import('@/views/BoardsView.vue'),
    meta: { title: '看板', requiresAuth: true }
  },
  {
    path: '/boards/:id',
    name: 'BoardDetail',
    component: () => import('@/views/BoardDetailView.vue'),
    meta: { title: '看板详情', requiresAuth: true }
  },
  {
    path: '/boards/:id/kanban',
    name: 'BoardKanban',
    component: () => import('@/views/BoardKanbanView.vue'),
    meta: { title: '看板', requiresAuth: true }
  },
  {
    path: '/teams',
    name: 'Teams',
    component: () => import('@/views/TeamsView.vue'),
    meta: { title: '我的团队', requiresAuth: true }
  },
  {
    path: '/teams/:id',
    name: 'TeamDetail',
    component: () => import('@/views/TeamDetailView.vue'),
    meta: { title: '团队详情', requiresAuth: true }
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('@/views/SettingsView.vue'),
    meta: { title: '个人设置', requiresAuth: true }
  },
  {
    path: '/users',
    name: 'Users',
    component: () => import('@/views/UsersView.vue'),
    meta: { title: '用户管理', requiresAuth: true, requiresAdmin: true }
  },
  {
    path: '/system-logs',
    name: 'SystemLogs',
    component: () => import('@/views/SystemLogsView.vue'),
    meta: { title: '系统日志', requiresAuth: true, requiresAdmin: true }
  },
  {
    path: '/trash',
    name: 'Trash',
    component: () => import('@/views/TrashView.vue'),
    meta: { title: '回收站', requiresAuth: true, requiresAdmin: true }
  }
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
})

router.beforeEach(async (to, _from, next) => {
  // 设置页面标题
  document.title = `${to.meta.title || '看板'} - Kanban`

  const systemStore = useSystemStore()
  const userStore = useUserStore()
  const token = userStore.getToken()

  // 检查系统激活状态
  const activated = await systemStore.checkActivationStatus()

  // 系统未激活
  if (!activated) {
    if (to.name === 'Activate') {
      next()
    } else {
      next({ name: 'Activate' })
    }
    return
  }

  // 系统已激活，访问激活页面时跳转
  if (to.name === 'Activate') {
    if (token) {
      next({ name: 'Boards' })
    } else {
      next({ name: 'Login' })
    }
    return
  }

  // 检查是否需要认证
  const requiresAuth = to.meta.requiresAuth !== false

  if (requiresAuth && !token) {
    // 需要认证但未登录，跳转登录页
    next({ name: 'Login' })
    return
  }

  if (to.name === 'Login' && token) {
    // 已登录访问登录页，跳转看板
    next({ name: 'Boards' })
    return
  }

  // 检查是否需要管理员权限
  if (to.meta.requiresAdmin) {
    // 自动加载用户信息（刷新页面后 userInfo 为空）
    const userInfo = await userStore.fetchUserInfo()
    if (!userInfo) {
      // token 失效，跳转登录页
      next({ name: 'Login' })
      return
    }
    // 支持新的角色类型：system_admin 和 admin 都有管理员权限
    if (userInfo.role !== 'admin' && userInfo.role !== 'system_admin') {
      // 非管理员，跳转看板
      next({ name: 'Boards' })
      return
    }
  }

  next()
})

export default router
