<template>
  <div class="user-management">
    <el-card shadow="never">
      <template #header>
        <div class="header-row">
          <div class="title">用户管理</div>
          <div class="actions">
            <el-button type="primary" @click="openCreateDialog">创建用户</el-button>
            <el-button @click="loadUsers" :loading="loading">刷新</el-button>
          </div>
        </div>
      </template>

      <el-table :data="users" stripe style="width: 100%" v-loading="loading">
        <el-table-column prop="username" label="用户名" min-width="140" />
        <el-table-column prop="email" label="邮箱" min-width="200" />
        <el-table-column prop="is_admin" label="管理员" width="100">
          <template #default="scope">
            <el-tag :type="scope.row.is_admin ? 'danger' : 'info'">
              {{ scope.row.is_admin ? '是' : '否' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="is_active" label="启用" width="100">
          <template #default="scope">
            <el-tag :type="scope.row.is_active ? 'success' : 'warning'">
              {{ scope.row.is_active ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" min-width="180" />
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="scope">
            <el-button 
              type="primary" 
              size="small" 
              @click="openResetPasswordDialog(scope.row)"
            >
              重置密码
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="createDialogVisible" title="创建用户" width="520px" :close-on-click-modal="false">
      <el-form ref="formRef" :model="createForm" :rules="rules" label-width="110px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="createForm.username" placeholder="请输入用户名（3-50个字符）" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="createForm.email" placeholder="请输入邮箱" />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input v-model="createForm.password" type="password" show-password placeholder="请输入密码" />
        </el-form-item>
        <el-form-item label="管理员" prop="is_admin">
          <el-switch v-model="createForm.is_admin" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="createLoading" @click="submitCreate">创建</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="resetPasswordDialogVisible" title="重置密码" width="520px" :close-on-click-modal="false">
      <el-form ref="resetFormRef" :model="resetPasswordForm" :rules="resetPasswordRules" label-width="110px">
        <el-form-item label="用户名">
          <el-input v-model="resetPasswordForm.username" disabled />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input 
            v-model="resetPasswordForm.newPassword" 
            type="password" 
            show-password 
            placeholder="请输入新密码（至少6位）" 
          />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input 
            v-model="resetPasswordForm.confirmPassword" 
            type="password" 
            show-password 
            placeholder="请再次输入新密码" 
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="resetPasswordDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="resetPasswordLoading" @click="submitResetPassword">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { authApi } from '@/api/auth'

type AdminUserRow = {
  id: string
  username: string
  email: string
  is_admin: boolean
  is_active: boolean
  created_at?: string
}

const loading = ref(false)
const users = ref<AdminUserRow[]>([])

const createDialogVisible = ref(false)
const createLoading = ref(false)
const formRef = ref()

const createForm = ref({
  username: '',
  email: '',
  password: '',
  is_admin: false
})

const resetPasswordDialogVisible = ref(false)
const resetPasswordLoading = ref(false)
const resetFormRef = ref()

const resetPasswordForm = ref({
  username: '',
  newPassword: '',
  confirmPassword: ''
})

const rules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 50, message: '用户名长度为3-50个字符', trigger: 'blur' }
  ],
  email: [{ required: true, message: '请输入邮箱', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码长度至少6位', trigger: 'blur' }
  ]
}

const resetPasswordRules = {
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, message: '密码长度至少6位', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_rule: any, value: string, callback: any) => {
        if (value !== resetPasswordForm.value.newPassword) {
          callback(new Error('两次输入的密码不一致'))
        } else {
          callback()
        }
      },
      trigger: 'blur'
    }
  ]
}

const loadUsers = async () => {
  loading.value = true
  try {
    const res = await authApi.listUsers({ skip: 0, limit: 200 })
    if (res.success) {
      users.value = (res.data?.users || []) as AdminUserRow[]
    } else {
      ElMessage.error(res.message || '获取用户列表失败')
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '获取用户列表失败')
  } finally {
    loading.value = false
  }
}

const openCreateDialog = () => {
  createForm.value = { username: '', email: '', password: '', is_admin: false }
  createDialogVisible.value = true
}

const submitCreate = async () => {
  if (!formRef.value) return

  await formRef.value.validate(async (valid: boolean) => {
    if (!valid) return

    createLoading.value = true
    try {
      const res = await authApi.createUser({
        username: createForm.value.username,
        email: createForm.value.email,
        password: createForm.value.password,
        is_admin: createForm.value.is_admin
      })

      if (res.success) {
        ElMessage.success('用户创建成功')
        createDialogVisible.value = false
        await loadUsers()
      } else {
        ElMessage.error(res.message || '用户创建失败')
      }
    } catch (e: any) {
      ElMessage.error(e?.message || '用户创建失败')
    } finally {
      createLoading.value = false
    }
  })
}

const openResetPasswordDialog = (user: AdminUserRow) => {
  resetPasswordForm.value = {
    username: user.username,
    newPassword: '',
    confirmPassword: ''
  }
  resetPasswordDialogVisible.value = true
}

const submitResetPassword = async () => {
  if (!resetFormRef.value) return

  await resetFormRef.value.validate(async (valid: boolean) => {
    if (!valid) return

    resetPasswordLoading.value = true
    try {
      const res = await authApi.resetPassword(
        resetPasswordForm.value.username,
        resetPasswordForm.value.newPassword
      )

      if (res.success) {
        ElMessage.success('密码重置成功')
        resetPasswordDialogVisible.value = false
      } else {
        ElMessage.error(res.message || '密码重置失败')
      }
    } catch (e: any) {
      ElMessage.error(e?.message || '密码重置失败')
    } finally {
      resetPasswordLoading.value = false
    }
  })
}

onMounted(async () => {
  await loadUsers()
})
</script>

<style scoped>
.header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.title {
  font-size: 16px;
  font-weight: 600;
}
.actions {
  display: flex;
  gap: 8px;
}

/* 移动端优化 */
@media (max-width: 768px) {
  .user-management {
    padding: 12px;
  }

  .header-row {
    flex-direction: column;
    gap: 12px;
    align-items: flex-start;
  }

  .actions {
    width: 100%;
    
    .el-button {
      flex: 1;
    }
  }

  /* 表格在移动端隐藏部分列 */
  :deep(.el-table) {
    font-size: 13px;
  }

  :deep(.el-table__cell) {
    padding: 8px 0;
  }
}
</style>
