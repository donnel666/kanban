<script setup lang="ts">
import { ref, computed, onMounted, h } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage, useDialog, type DataTableColumns, NTag, NButton, NSpace, NText } from 'naive-ui'
import { useUserManagementStore } from '@/stores/userManagement'
import { type User, type UserRole, getErrorMessage, checkUsername } from '@/api/userManagement'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const userManagementStore = useUserManagementStore()
const userStore = useUserStore()

// 搜索关键词
const searchValue = ref('')

// 创建用户弹窗
const showCreateModal = ref(false)
const createForm = ref({
  username: '',
  password: '',
  display_name: '',
  role: 'member' as UserRole
})
const creating = ref(false)
const createUsernameError = ref('')
const checkingCreateUsername = ref(false)

// 编辑用户弹窗
const showEditModal = ref(false)
const editForm = ref({
  id: 0,
  username: '',
  originalUsername: '',
  display_name: '',
  role: 'member' as UserRole
})
const editing = ref(false)
const usernameError = ref('')
const checkingUsername = ref(false)

// 重置密码弹窗
const showResetPasswordModal = ref(false)
const resetPasswordForm = ref({
  userId: 0,
  username: '',
  password: ''
})
const resetting = ref(false)

// 角色选项（根据当前用户角色动态计算）
// 系统管理员可以设置：member、admin
// 普通管理员只能设置：member
const roleOptions = computed(() => {
  const options = [{ label: '普通成员', value: 'member' }]
  // 只有系统管理员可以设置管理员角色
  if (userStore.isSystemAdmin) {
    options.push({ label: '管理员', value: 'admin' })
  }
  return options
})

// 编辑时是否可以修改角色
// 普通管理员不能修改管理员/系统管理员的角色
const canEditRole = computed(() => {
  // 系统管理员可以修改任何非系统管理员的角色
  if (userStore.isSystemAdmin) {
    return editForm.value.role !== 'system_admin'
  }
  // 普通管理员只能修改普通成员的角色（实际上也只能设置为 member）
  return editForm.value.role === 'member'
})

// 表格列定义
const columns: DataTableColumns<User> = [
  { title: 'ID', key: 'id', width: 80 },
  { title: '用户名', key: 'username', width: 150 },
  { title: '显示名称', key: 'display_name', width: 150 },
  {
    title: '角色',
    key: 'role',
    width: 120,
    render(row) {
      const roleMap: Record<string, { type: string; label: string }> = {
        system_admin: { type: 'error', label: '系统管理员' },
        admin: { type: 'warning', label: '管理员' },
        member: { type: 'default', label: '成员' }
      }
      const roleInfo = roleMap[row.role] ?? { type: 'default', label: '成员' }
      return h(NTag, {
        type: roleInfo.type as 'error' | 'warning' | 'default',
        size: 'small'
      }, { default: () => roleInfo.label })
    }
  },
  {
    title: '状态',
    key: 'is_active',
    width: 100,
    render(row) {
      return h(NTag, {
        type: row.is_active ? 'success' : 'error',
        size: 'small'
      }, { default: () => row.is_active ? '启用' : '禁用' })
    }
  },
  {
    title: '创建时间',
    key: 'created_at',
    width: 180,
    render(row) {
      return new Date(row.created_at).toLocaleString('zh-CN')
    }
  },
  {
    title: '操作',
    key: 'actions',
    width: 280,
    render(row) {
      const isSelf = row.id === userStore.userInfo?.id
      return h(NSpace, { size: 'small' }, {
        default: () => [
          h(NButton, {
            size: 'small',
            onClick: () => openEditModal(row)
          }, { default: () => '编辑' }),
          h(NButton, {
            size: 'small',
            onClick: () => openResetPasswordModal(row)
          }, { default: () => '重置密码' }),
          h(NButton, {
            size: 'small',
            type: row.is_active ? 'error' : 'success',
            disabled: isSelf,
            onClick: () => handleToggleStatus(row)
          }, { default: () => row.is_active ? '禁用' : '启用' })
        ]
      })
    }
  }
]

// 加载用户列表
onMounted(async () => {
  // 检查管理员权限
  if (!userStore.isAdmin) {
    message.warning('无权限访问此页面')
    router.replace('/boards')
    return
  }

  try {
    await userManagementStore.fetchUsers()
  } catch (error) {
    message.error(getErrorMessage(error, '加载用户列表失败'))
  }
})

// 搜索
async function handleSearch() {
  try {
    await userManagementStore.fetchUsers(1, 20, searchValue.value.trim())
  } catch (error) {
    message.error(getErrorMessage(error, '搜索失败'))
  }
}

// 分页变化
async function handlePageChange(page: number) {
  try {
    await userManagementStore.fetchUsers(page, userManagementStore.pagination.page_size, searchValue.value.trim())
  } catch (error) {
    message.error(getErrorMessage(error, '加载失败'))
  }
}

// 打开创建弹窗
function openCreateModal() {
  createForm.value = {
    username: '',
    password: '',
    display_name: '',
    role: 'member'
  }
  createUsernameError.value = ''
  showCreateModal.value = true
}

// 校验创建用户名唯一性
async function validateCreateUsername() {
  const username = createForm.value.username.trim()
  if (!username) {
    createUsernameError.value = ''
    return true
  }
  if (username.length < 3) {
    createUsernameError.value = '用户名至少3个字符'
    return false
  }
  checkingCreateUsername.value = true
  try {
    const res = await checkUsername(username)
    if (!res.data.data.available) {
      createUsernameError.value = '用户名已存在'
      return false
    }
    createUsernameError.value = ''
    return true
  } catch {
    createUsernameError.value = '校验失败'
    return false
  } finally {
    checkingCreateUsername.value = false
  }
}

// 创建用户
async function handleCreate() {
  if (!createForm.value.username.trim()) {
    message.warning('请输入用户名')
    return
  }
  if (!createForm.value.password || createForm.value.password.length < 6) {
    message.warning('密码长度至少6位')
    return
  }
  if (!createForm.value.display_name.trim()) {
    message.warning('请输入显示名称')
    return
  }
  if (createUsernameError.value) {
    message.warning(createUsernameError.value)
    return
  }
  if (!(await validateCreateUsername())) {
    return
  }

  creating.value = true
  try {
    await userManagementStore.addUser({
      username: createForm.value.username.trim(),
      password: createForm.value.password,
      display_name: createForm.value.display_name.trim(),
      role: createForm.value.role
    })
    message.success('创建成功')
    showCreateModal.value = false
  } catch (error) {
    message.error(getErrorMessage(error, '创建失败'))
  } finally {
    creating.value = false
  }
}

// 打开编辑弹窗
function openEditModal(user: User) {
  editForm.value = {
    id: user.id,
    username: user.username,
    originalUsername: user.username,
    display_name: user.display_name,
    role: user.role
  }
  usernameError.value = ''
  showEditModal.value = true
}

// 校验用户名唯一性
async function validateUsername() {
  const username = editForm.value.username.trim()
  if (!username || username === editForm.value.originalUsername) {
    usernameError.value = ''
    return true
  }
  if (username.length < 3) {
    usernameError.value = '用户名至少3个字符'
    return false
  }
  checkingUsername.value = true
  try {
    const res = await checkUsername(username, editForm.value.id)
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

// 编辑用户
async function handleEdit() {
  if (!editForm.value.username.trim()) {
    message.warning('请输入用户名')
    return
  }
  if (!editForm.value.display_name.trim()) {
    message.warning('请输入显示名称')
    return
  }
  if (usernameError.value) {
    message.warning(usernameError.value)
    return
  }
  if (!(await validateUsername())) {
    return
  }

  editing.value = true
  try {
    await userManagementStore.editUser(editForm.value.id, {
      username: editForm.value.username.trim(),
      display_name: editForm.value.display_name.trim(),
      role: editForm.value.role
    })
    message.success('更新成功')
    showEditModal.value = false
  } catch (error) {
    message.error(getErrorMessage(error, '更新失败'))
  } finally {
    editing.value = false
  }
}

// 打开重置密码弹窗
function openResetPasswordModal(user: User) {
  resetPasswordForm.value = {
    userId: user.id,
    username: user.username,
    password: ''
  }
  showResetPasswordModal.value = true
}

// 重置密码
async function handleResetPassword() {
  if (!resetPasswordForm.value.password || resetPasswordForm.value.password.length < 6) {
    message.warning('密码长度至少6位')
    return
  }

  resetting.value = true
  try {
    await userManagementStore.resetPassword(
      resetPasswordForm.value.userId,
      resetPasswordForm.value.password
    )
    message.success('密码重置成功')
    showResetPasswordModal.value = false
  } catch (error) {
    message.error(getErrorMessage(error, '重置失败'))
  } finally {
    resetting.value = false
  }
}

// 切换用户状态
function handleToggleStatus(user: User) {
  const action = user.is_active ? '禁用' : '启用'
  dialog.warning({
    title: `确认${action}`,
    content: `确定要${action}用户 "${user.display_name}" 吗？`,
    positiveText: '确定',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await userManagementStore.toggleUserStatus(user.id, !user.is_active)
        message.success(`${action}成功`)
      } catch (error) {
        message.error(getErrorMessage(error, `${action}失败`))
      }
    }
  })
}
</script>

<template>
  <div class="users-view">
    <div class="page-header">
      <h2 class="page-title">用户管理</h2>
      <div class="header-actions">
        <n-input-group>
          <n-input
            v-model:value="searchValue"
            placeholder="搜索用户名或显示名称"
            clearable
            style="width: 240px"
            @keyup.enter="handleSearch"
          />
          <n-button type="primary" @click="handleSearch">搜索</n-button>
        </n-input-group>
        <n-button type="primary" @click="openCreateModal">创建用户</n-button>
      </div>
    </div>

    <n-card class="table-card">
      <n-data-table
        :columns="columns"
        :data="userManagementStore.users"
        :loading="userManagementStore.loading"
        :bordered="false"
        :single-line="false"
        flex-height
        class="data-table"
      />
      <div class="pagination-wrapper">
        <n-pagination
          v-model:page="userManagementStore.pagination.page"
          :page-count="userManagementStore.pagination.total_pages"
          :page-size="userManagementStore.pagination.page_size"
          show-size-picker
          :page-sizes="[10, 20, 50]"
          @update:page="handlePageChange"
        />
      </div>
    </n-card>

    <!-- 创建用户弹窗 -->
    <n-modal v-model:show="showCreateModal" preset="dialog" title="创建用户" style="width: 500px">
      <n-form label-placement="left" label-width="80">
        <n-form-item label="用户名" required :validation-status="createUsernameError ? 'error' : undefined" :feedback="createUsernameError">
          <n-input
            v-model:value="createForm.username"
            placeholder="请输入用户名"
            maxlength="50"
            :loading="checkingCreateUsername"
            @blur="validateCreateUsername"
          />
        </n-form-item>
        <n-form-item label="密码" required>
          <n-input
            v-model:value="createForm.password"
            type="password"
            placeholder="请输入密码（至少6位）"
            maxlength="50"
            show-password-on="click"
          />
        </n-form-item>
        <n-form-item label="显示名称" required>
          <n-input
            v-model:value="createForm.display_name"
            placeholder="请输入显示名称"
            maxlength="100"
          />
        </n-form-item>
        <n-form-item label="角色">
          <n-select
            v-model:value="createForm.role"
            :options="roleOptions"
          />
        </n-form-item>
      </n-form>
      <template #action>
        <n-button @click="showCreateModal = false">取消</n-button>
        <n-button type="primary" :loading="creating" @click="handleCreate">创建</n-button>
      </template>
    </n-modal>

    <!-- 编辑用户弹窗 -->
    <n-modal v-model:show="showEditModal" preset="dialog" title="编辑用户" style="width: 500px">
      <n-form label-placement="left" label-width="80">
        <n-form-item label="用户名" required :validation-status="usernameError ? 'error' : undefined" :feedback="usernameError">
          <n-input
            v-model:value="editForm.username"
            placeholder="请输入用户名"
            maxlength="50"
            :loading="checkingUsername"
            @blur="validateUsername"
          />
        </n-form-item>
        <n-form-item label="显示名称" required>
          <n-input
            v-model:value="editForm.display_name"
            placeholder="请输入显示名称"
            maxlength="100"
          />
        </n-form-item>
        <n-form-item label="角色">
          <div style="width: 100%;">
            <n-select
              v-model:value="editForm.role"
              :options="roleOptions"
              :disabled="!canEditRole"
            />
            <n-text v-if="!canEditRole" depth="3" style="display: block; font-size: 12px; margin-top: 4px;">
              {{ editForm.role === 'system_admin' ? '系统管理员角色不可修改' : '只有系统管理员可以修改管理员角色' }}
            </n-text>
          </div>
        </n-form-item>
      </n-form>
      <template #action>
        <n-button @click="showEditModal = false">取消</n-button>
        <n-button type="primary" :loading="editing" @click="handleEdit">保存</n-button>
      </template>
    </n-modal>

    <!-- 重置密码弹窗 -->
    <n-modal v-model:show="showResetPasswordModal" preset="dialog" title="重置密码" style="width: 500px">
      <n-form label-placement="left" label-width="80">
        <n-form-item label="用户">
          <n-input :value="resetPasswordForm.username" disabled />
        </n-form-item>
        <n-form-item label="新密码" required>
          <n-input
            v-model:value="resetPasswordForm.password"
            type="password"
            placeholder="请输入新密码（至少6位）"
            maxlength="50"
            show-password-on="click"
          />
        </n-form-item>
      </n-form>
      <template #action>
        <n-button @click="showResetPasswordModal = false">取消</n-button>
        <n-button type="primary" :loading="resetting" @click="handleResetPassword">确认重置</n-button>
      </template>
    </n-modal>
  </div>
</template>

<style scoped>
.users-view {
  height: calc(100vh - 56px - 48px);
  display: flex;
  flex-direction: column;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  flex-shrink: 0;
}

.page-title {
  font-size: 20px;
  font-weight: 600;
  color: #333;
  margin: 0;
}

.header-actions {
  display: flex;
  gap: 12px;
}

.table-card {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.table-card :deep(.n-card__content) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.data-table {
  flex: 1;
  min-height: 0;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
  flex-shrink: 0;
}
</style>
