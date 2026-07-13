<template>
  <div class="settings">
    <!-- 页面标题 -->
    <div class="page-header">
      <h1 class="page-title">
        <el-icon><Setting /></el-icon>
        {{ pageTitle }}
      </h1>
      <p class="page-description">
        {{ pageDescription }}
      </p>
    </div>

    <el-row :gutter="24">
      <!-- 左侧：设置菜单 -->
      <el-col :span="6" v-show="currentSection !== 'personal'">
        <el-card class="settings-menu" shadow="never">
          <el-menu
            :default-active="activeTab"
            @select="handleMenuSelect"
            class="settings-nav"
          >
            <!-- 系统配置菜单 -->
            <template v-if="currentSection === 'config'">
              <el-menu-item index="config">
                <el-icon><Tools /></el-icon>
                <span>配置管理</span>
              </el-menu-item>
              <el-menu-item index="cache">
                <el-icon><Coin /></el-icon>
                <span>缓存管理</span>
              </el-menu-item>
            </template>

            <!-- 系统管理菜单 -->
            <template v-else-if="currentSection === 'admin'">
              <el-menu-item v-if="authStore.isAdmin" index="users">
                <el-icon><User /></el-icon>
                <span>用户管理</span>
              </el-menu-item>
              <el-menu-item v-if="authStore.isAdmin" index="subscriptions">
                <el-icon><User /></el-icon>
                <span>订阅管理</span>
              </el-menu-item>
              <el-menu-item index="database">
                <el-icon><Monitor /></el-icon>
                <span>数据库管理</span>
              </el-menu-item>
              <el-menu-item index="logs">
                <el-icon><Document /></el-icon>
                <span>操作日志</span>
              </el-menu-item>
              <el-menu-item index="sync">
                <el-icon><Refresh /></el-icon>
                <span>多数据源同步</span>
              </el-menu-item>
            </template>
          </el-menu>
        </el-card>

        <!-- 用户管理 -->
        <el-card v-show="activeTab === 'users'" class="settings-content" shadow="never">
          <template #header>
            <h3>用户管理</h3>
          </template>

          <div class="settings-section">
            <el-alert
              title="用户管理"
              type="info"
              description="管理员创建/查看用户"
              :closable="false"
              style="margin-bottom: 20px;"
            />
            <el-button type="primary" @click="goToUserManagement">进入用户管理</el-button>
          </div>
        </el-card>

        <!-- 订阅管理 -->
        <el-card v-show="activeTab === 'subscriptions'" class="settings-content" shadow="never">
          <template #header>
            <h3>订阅管理</h3>
          </template>

          <div class="settings-section">
            <el-alert
              title="订阅管理"
              type="info"
              description="管理员为用户开通/续期订阅，配置市场/模型白名单与额度"
              :closable="false"
              style="margin-bottom: 20px;"
            />
            <el-button type="primary" @click="goToSubscriptionManagement">进入订阅管理</el-button>
          </div>
        </el-card>
      </el-col>

      <!-- 右侧：设置内容 -->
      <el-col :span="currentSection === 'personal' ? 24 : 18">
        <!-- 个人设置合并视图 -->
        <el-card v-show="activeTab === 'personal-merged'" class="settings-content" shadow="never">
          <template #header>
            <div class="personal-settings-header">
              <h3>个人设置</h3>
              <el-button type="primary" @click="saveAllPersonalSettings" :loading="isSavingAll">
                保存设置
              </el-button>
            </div>
          </template>
          
          <el-form :model="allSettings" label-width="120px">
            <!-- 通用设置 -->
            <div class="settings-section">
              <h4 class="settings-section-title">
                <el-icon><User /></el-icon>
                通用设置
              </h4>
              
              <el-row :gutter="24">
                <el-col :span="12">
                  <el-form-item label="用户名">
                    <el-input v-model="allSettings.general.username" disabled />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="邮箱">
                    <el-input v-model="allSettings.general.email" />
                  </el-form-item>
                </el-col>
              </el-row>
            </div>

            <el-divider />

            <!-- 外观设置 -->
            <div class="settings-section">
              <h4 class="settings-section-title">
                <el-icon><Brush /></el-icon>
                外观设置
              </h4>
              
              <el-row :gutter="24">
                <el-col :span="12">
                  <el-form-item label="主题模式">
                    <el-radio-group v-model="allSettings.appearance.theme" @change="handleThemeChange">
                      <el-radio label="light">浅色</el-radio>
                      <el-radio label="dark">深色</el-radio>
                      <el-radio label="auto">自动</el-radio>
                    </el-radio-group>
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="侧边栏宽度">
                    <el-slider
                      v-model="allSettings.appearance.sidebarWidth"
                      :min="200"
                      :max="400"
                      :step="20"
                      show-input
                    />
                  </el-form-item>
                </el-col>
              </el-row>
            </div>

            <el-divider />

            <!-- 分析偏好 -->
            <div class="settings-section">
              <h4 class="settings-section-title">
                <el-icon><TrendCharts /></el-icon>
                分析偏好
              </h4>
              
              <el-row :gutter="24">
                <el-col :span="12">
                  <el-form-item label="默认市场">
                    <el-select v-model="allSettings.analysis.defaultMarket">
                      <el-option label="A股" value="A股" />
                      <el-option label="美股" value="美股" />
                      <el-option label="港股" value="港股" />
                    </el-select>
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="自动刷新">
                    <el-switch v-model="allSettings.analysis.autoRefresh" />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="刷新间隔">
                    <el-input-number
                      v-model="allSettings.analysis.refreshInterval"
                      :min="10"
                      :max="300"
                      :step="10"
                      :disabled="!allSettings.analysis.autoRefresh"
                    />
                    <span style="margin-left: 8px; font-size: 12px;">秒</span>
                  </el-form-item>
                </el-col>
              </el-row>
            </div>

            <el-divider />

            <!-- 通知设置 -->
            <div class="settings-section">
              <h4 class="settings-section-title">
                <el-icon><Bell /></el-icon>
                通知设置
              </h4>
              
              <el-row :gutter="24">
                <el-col :span="8">
                  <el-form-item label="桌面通知">
                    <el-switch v-model="allSettings.notifications.desktop" />
                  </el-form-item>
                </el-col>
                <el-col :span="8">
                  <el-form-item label="分析完成">
                    <el-switch v-model="allSettings.notifications.analysisComplete" />
                  </el-form-item>
                </el-col>
                <el-col :span="8">
                  <el-form-item label="系统维护">
                    <el-switch v-model="allSettings.notifications.systemMaintenance" />
                  </el-form-item>
                </el-col>
              </el-row>
            </div>

            <el-divider />

            <!-- 安全设置 -->
            <div class="settings-section">
              <h4 class="settings-section-title">
                <el-icon><Lock /></el-icon>
                安全设置
              </h4>
              
              <el-form-item label="修改密码">
                <el-button type="primary" @click="changePasswordDialogVisible = true">
                  修改密码
                </el-button>
              </el-form-item>
            </div>
          </el-form>
        </el-card>

        <!-- 配置管理 -->
        <el-card v-show="activeTab === 'config'" class="settings-content" shadow="never">
          <template #header>
            <h3>配置管理</h3>
          </template>

          <div class="config-content">
            <el-alert
              title="配置管理"
              type="info"
              description="管理 LLM 配置、数据源配置和市场分类配置"
              :closable="false"
              style="margin-bottom: 20px;"
            />
            <el-button type="primary" @click="goToConfigManagement">
              进入配置管理
            </el-button>
          </div>
        </el-card>

        <!-- 缓存管理 -->
        <el-card v-show="activeTab === 'cache'" class="settings-content" shadow="never">
          <template #header>
            <h3>缓存管理</h3>
          </template>

          <div class="settings-section">
            <el-alert
              title="缓存管理"
              type="info"
              description="管理系统缓存，清理过期数据"
              :closable="false"
              style="margin-bottom: 20px;"
            />
            <el-button type="primary" @click="goToCacheManagement">
              进入缓存管理
            </el-button>
          </div>
        </el-card>

        <!-- 数据库管理 -->
        <el-card v-show="activeTab === 'database'" class="settings-content" shadow="never">
          <template #header>
            <h3>数据库管理</h3>
          </template>

          <div class="database-content">
            <el-alert
              title="数据库管理"
              type="info"
              description="管理数据库连接、备份和恢复"
              :closable="false"
              style="margin-bottom: 20px;"
            />
            <el-button type="primary" @click="goToDatabaseManagement">
              进入数据库管理
            </el-button>
          </div>
        </el-card>

        <!-- 操作日志 -->
        <el-card v-show="activeTab === 'logs'" class="settings-content" shadow="never">
          <template #header>
            <h3>操作日志</h3>
          </template>

          <div class="logs-content">
            <el-alert
              title="操作日志"
              type="info"
              description="查看系统操作日志和审计记录"
              :closable="false"
              style="margin-bottom: 20px;"
            />
            <el-button type="primary" @click="goToOperationLogs">
              查看操作日志
            </el-button>
          </div>
        </el-card>

        <!-- 多数据源同步 -->
        <el-card v-show="activeTab === 'sync'" class="settings-content" shadow="never">
          <template #header>
            <h3>多数据源同步</h3>
          </template>

          <div class="sync-content">
            <el-alert
              title="多数据源同步"
              type="info"
              description="管理多个数据源的同步配置和状态"
              :closable="false"
              style="margin-bottom: 20px;"
            />
            <el-button type="primary" @click="goToMultiSourceSync">
              进入同步管理
            </el-button>
          </div>
        </el-card>


      </el-col>
    </el-row>

    <!-- 修改密码对话框 -->
    <el-dialog
      v-model="changePasswordDialogVisible"
      title="修改密码"
      width="500px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="changePasswordFormRef"
        :model="changePasswordForm"
        :rules="changePasswordRules"
        label-width="100px"
      >
        <el-form-item label="当前密码" prop="oldPassword">
          <el-input
            v-model="changePasswordForm.oldPassword"
            type="password"
            placeholder="请输入当前密码"
            show-password
          />
        </el-form-item>

        <el-form-item label="新密码" prop="newPassword">
          <el-input
            v-model="changePasswordForm.newPassword"
            type="password"
            placeholder="请输入新密码（至少6位）"
            show-password
          />
        </el-form-item>

        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input
            v-model="changePasswordForm.confirmPassword"
            type="password"
            placeholder="请再次输入新密码"
            show-password
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="changePasswordDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="changePasswordLoading" @click="handleChangePassword">
          确认修改
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAppStore } from '@/stores/app'
import { useAuthStore } from '@/stores/auth'
import {
  Setting,
  User,
  Brush,
  TrendCharts,
  Bell,
  Lock,
  Tools,
  Monitor,
  Coin,
  Document,
  Refresh,
  DataAnalysis
} from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()
const appStore = useAppStore()
const authStore = useAuthStore()

// 当前分组：personal（个人设置）、config（系统配置）、admin（系统管理）
const currentSection = ref('personal')

// 批量保存状态
const isSavingAll = ref(false)

// 页面标题和描述
const pageTitle = computed(() => {
  if (currentSection.value === 'personal') {
    return '个人设置'
  }
  switch (currentSection.value) {
    case 'config':
      return '系统配置'
    case 'admin':
      return '系统管理'
    default:
      return '设置'
  }
})

const pageDescription = computed(() => {
  if (currentSection.value === 'personal') {
    return '个性化配置和偏好设置'
  }
  switch (currentSection.value) {
    case 'config':
      return 'LLM、数据源和缓存配置'
    case 'admin':
      return '数据库、日志和同步管理'
    default:
      return '个性化配置和系统管理'
  }
})

// 响应式数据
const activeTab = ref('general')

// 根据路由路径确定当前分组和默认激活的标签
const updateSectionFromRoute = () => {
  const path = route.path

  if (path === '/settings/personal') {
    // 个人设置页面 - 直接显示合并视图，不显示左侧菜单
    currentSection.value = 'personal'
    activeTab.value = 'personal-merged'
  } else if (path === '/settings') {
    // 兼容旧的 /settings 路由，显示提示信息
    currentSection.value = 'personal'
    activeTab.value = 'personal-merged'
    
    // 可以添加一个提示，告诉用户新的路由结构
    // 这里暂时保持兼容性，直接显示个人设置
  } else if (path === '/settings/config') {
    currentSection.value = 'config'
    activeTab.value = 'config'
  } else if (path === '/settings/cache') {
    currentSection.value = 'config'
    activeTab.value = 'cache'
  } else if (path === '/settings/database') {
    currentSection.value = 'admin'
    activeTab.value = 'database'
  } else if (path === '/settings/logs') {
    currentSection.value = 'admin'
    activeTab.value = 'logs'
  } else if (path === '/settings/sync') {
    currentSection.value = 'admin'
    activeTab.value = 'sync'
  } else if (path === '/settings/users') {
    currentSection.value = 'admin'
    activeTab.value = 'users'
  } else if (path === '/settings/subscriptions') {
    currentSection.value = 'admin'
    activeTab.value = 'subscriptions'
  }
}

// 监听路由变化
watch(() => route.path, updateSectionFromRoute, { immediate: true })

// 从 authStore 获取用户信息（使用 computed 实现响应式）
// 统一的所有设置对象
const allSettings = ref({
  general: {
    username: authStore.user?.username || 'admin',
    email: authStore.user?.email || 'admin@example.com'
  },
  appearance: {
    theme: authStore.user?.preferences?.ui_theme || 'dark',
    sidebarWidth: authStore.user?.preferences?.sidebar_width || 240
  },
  analysis: {
    defaultMarket: authStore.user?.preferences?.default_market || 'A股',
    autoRefresh: authStore.user?.preferences?.auto_refresh || false,
    refreshInterval: authStore.user?.preferences?.refresh_interval || 60
  },
  notifications: {
    desktop: authStore.user?.preferences?.desktop_notifications || false,
    analysisComplete: authStore.user?.preferences?.analysis_complete_notification || false,
    systemMaintenance: authStore.user?.preferences?.system_maintenance_notification || false
  }
})

// 监听用户信息变化，同步更新设置
watch(() => authStore.user, (newUser) => {
  if (newUser) {
    // 更新通用设置
    allSettings.value.general.username = newUser.username || 'admin'
    allSettings.value.general.email = newUser.email || 'admin@example.com'

    // 更新外观设置
    allSettings.value.appearance.theme = newUser.preferences?.ui_theme || 'light'
    allSettings.value.appearance.sidebarWidth = newUser.preferences?.sidebar_width || 240

    // 更新分析偏好
    allSettings.value.analysis.defaultMarket = newUser.preferences?.default_market || 'A股'
    allSettings.value.analysis.autoRefresh = newUser.preferences?.auto_refresh ?? true
    allSettings.value.analysis.refreshInterval = newUser.preferences?.refresh_interval || 30

    // 更新通知设置
    allSettings.value.notifications.desktop = newUser.preferences?.desktop_notifications ?? true
    allSettings.value.notifications.analysisComplete = newUser.preferences?.analysis_complete_notification ?? true
    allSettings.value.notifications.systemMaintenance = newUser.preferences?.system_maintenance_notification ?? true
  }
}, { deep: true })

// 方法
const handleMenuSelect = (index: string) => {
  activeTab.value = index
}

const handleThemeChange = (theme: any) => {
  appStore.setTheme(theme as any)
}

type SaveOptions = {
  silentSuccess?: boolean
}

const saveGeneralSettings = async (options: SaveOptions = {}) => {
  try {
    // 调用 authStore 更新用户信息
    const success = await authStore.updateUserInfo({
      email: allSettings.value.general.email
    }, { silentSuccess: options.silentSuccess })

    if (success) {
      if (!options.silentSuccess) {
        ElMessage.success('通用设置已保存')
      }
      return true
    }

    throw new Error('保存通用设置失败')
  } catch (error) {
    console.error('保存通用设置失败:', error)
    ElMessage.error('保存通用设置失败')
    return false
  }
}

const saveAppearanceSettings = async (options: SaveOptions = {}) => {
  try {
    // 更新本地 store（立即生效）
    appStore.setSidebarWidth(allSettings.value.appearance.sidebarWidth)
    appStore.setTheme(allSettings.value.appearance.theme as any)

    // 保存到后端
    const success = await authStore.updateUserInfo({
      preferences: {
        ui_theme: allSettings.value.appearance.theme,
        sidebar_width: allSettings.value.appearance.sidebarWidth
      } as any
    }, { silentSuccess: options.silentSuccess })

    if (success) {
      if (!options.silentSuccess) {
        ElMessage.success('外观设置已保存')
      }
      return true
    }

    throw new Error('保存外观设置失败')
  } catch (error) {
    console.error('保存外观设置失败:', error)
    ElMessage.error('保存外观设置失败')
    return false
  }
}

const saveAnalysisSettings = async (options: SaveOptions = {}) => {
  try {
    // 更新本地 store（立即生效）
    appStore.updatePreferences({
      defaultMarket: allSettings.value.analysis.defaultMarket as any,
      autoRefresh: allSettings.value.analysis.autoRefresh,
      refreshInterval: allSettings.value.analysis.refreshInterval
    })

    // 保存到后端
    const success = await authStore.updateUserInfo({
      preferences: {
        default_market: allSettings.value.analysis.defaultMarket,
        auto_refresh: allSettings.value.analysis.autoRefresh,
        refresh_interval: allSettings.value.analysis.refreshInterval
      } as any
    }, { silentSuccess: options.silentSuccess })

    if (success) {
      if (!options.silentSuccess) {
        ElMessage.success('分析偏好已保存')
      }
      return true
    }

    throw new Error('保存分析偏好失败')
  } catch (error) {
    console.error('保存分析偏好失败:', error)
    ElMessage.error('保存分析偏好失败')
    return false
  }
}

const saveNotificationSettings = async (options: SaveOptions = {}) => {
  try {
    // 保存到后端
    const success = await authStore.updateUserInfo({
      preferences: {
        desktop_notifications: allSettings.value.notifications.desktop,
        analysis_complete_notification: allSettings.value.notifications.analysisComplete,
        system_maintenance_notification: allSettings.value.notifications.systemMaintenance
      } as any
    }, { silentSuccess: options.silentSuccess })

    if (success) {
      if (!options.silentSuccess) {
        ElMessage.success('通知设置已保存')
      }
      return true
    }

    throw new Error('保存通知设置失败')
  } catch (error) {
    console.error('保存通知设置失败:', error)
    ElMessage.error('保存通知设置失败')
    return false
  }
}

// 导航函数
const goToConfigManagement = () => {
  router.push('/settings/config')
}

const goToCacheManagement = () => {
  router.push('/settings/cache')
}

const goToDatabaseManagement = () => {
  router.push('/settings/database')
}

const goToOperationLogs = () => {
  router.push('/settings/logs')
}

const goToMultiSourceSync = () => {
  router.push('/settings/sync')
}

const goToUserManagement = () => {
  router.push('/settings/users')
}

const goToSubscriptionManagement = () => {
  router.push('/settings/subscriptions')
}

// 保存个人设置
const saveAllPersonalSettings = async () => {
  isSavingAll.value = true
  
  try {
    // 并行保存所有设置
    const savePromises = [
      saveGeneralSettings({ silentSuccess: true }),
      saveAppearanceSettings({ silentSuccess: true }),
      saveAnalysisSettings({ silentSuccess: true }),
      saveNotificationSettings({ silentSuccess: true })
    ]
    
    const results = await Promise.all(savePromises)

    if (results.some(result => !result)) {
      ElMessage.error('部分设置保存失败，请检查后重试')
      return
    }
    
    ElMessage.success('设置已保存')
  } catch (error) {
    console.error('批量保存失败:', error)
    ElMessage.error('部分设置保存失败，请检查后重试')
  } finally {
    isSavingAll.value = false
  }
}

// 修改密码相关
const changePasswordDialogVisible = ref(false)
const changePasswordLoading = ref(false)
const changePasswordFormRef = ref()
const changePasswordForm = ref({
  oldPassword: '',
  newPassword: '',
  confirmPassword: ''
})

const validateConfirmPassword = (_rule: any, value: any, callback: any) => {
  if (value === '') {
    callback(new Error('请再次输入新密码'))
  } else if (value !== changePasswordForm.value.newPassword) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const changePasswordRules = {
  oldPassword: [
    { required: true, message: '请输入当前密码', trigger: 'blur' }
  ],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, message: '密码长度至少为6位', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, validator: validateConfirmPassword, trigger: 'blur' }
  ]
}

const handleChangePassword = async () => {
  if (!changePasswordFormRef.value) return

  await changePasswordFormRef.value.validate(async (valid: boolean) => {
    if (valid) {
      changePasswordLoading.value = true
      try {
        const success = await authStore.changePassword(
          changePasswordForm.value.oldPassword,
          changePasswordForm.value.newPassword
        )

        if (success) {
          ElMessage.success('密码修改成功，请重新登录')
          changePasswordDialogVisible.value = false
          changePasswordForm.value = {
            oldPassword: '',
            newPassword: '',
            confirmPassword: ''
          }
          // 延迟跳转到登录页
          setTimeout(() => {
            authStore.logout()
            router.push('/login')
          }, 1500)
        }
      } catch (error: any) {
        ElMessage.error(error.message || '密码修改失败')
      } finally {
        changePasswordLoading.value = false
      }
    }
  })
}



// 生命周期
onMounted(() => {
  // 从store加载设置
  allSettings.value.appearance.theme = appStore.theme
  allSettings.value.appearance.sidebarWidth = appStore.sidebarWidth
  
  allSettings.value.analysis.defaultMarket = appStore.preferences.defaultMarket
  allSettings.value.analysis.autoRefresh = appStore.preferences.autoRefresh
  allSettings.value.analysis.refreshInterval = appStore.preferences.refreshInterval
})
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';
@import '@/styles/mixins/responsive';

.settings {
  .page-header {
    margin-bottom: 24px;

    .page-title {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 24px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      margin: 0 0 8px 0;
    }

    .page-description {
      color: var(--el-text-color-regular);
      margin: 0;
    }
  }

  .settings-menu {
    .settings-nav {
      border: none;
    }
  }

  .settings-content {
    min-height: 500px;

    .setting-description {
      margin-left: 8px;
      font-size: 12px;
      color: var(--el-text-color-placeholder);
    }
  }

  // 个人设置合并视图样式 - 竖向分隔布局
  .personal-settings-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 32px;
    
    h3 {
      margin: 0;
      color: var(--el-text-color-primary);
    }
  }

  .settings-section {
    margin-bottom: 32px;
    
    &:last-child {
      margin-bottom: 0;
    }
  }

  .settings-section-title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 24px 0;
    font-size: 18px;
    font-weight: 600;
    color: var(--el-text-color-primary);
    
    .el-icon {
      color: var(--el-color-primary);
      font-size: 20px;
    }
  }

  .el-divider {
    margin: 32px 0;
    border-color: var(--el-border-color-lighter);
  }

  // 表单样式优化
  .el-form {
    .el-form-item {
      margin-bottom: 24px;
      
      .el-form-item__label {
        color: var(--el-text-color-regular);
        font-weight: 500;
        font-size: 14px;
      }
    }
  }

  // 响应式布局 - 个人设置全屏
  @include mobile {
    .personal-settings-header {
      flex-direction: column;
      align-items: flex-start;
      gap: 16px;
      margin-bottom: 24px;
      
      .el-button {
        width: 100%;
      }
    }
    
    .settings-section {
      margin-bottom: 24px;
    }
    
    .settings-section-title {
      font-size: 16px;
      margin-bottom: 20px;
    }
    
    .el-divider {
      margin: 24px 0;
    }
    
    .el-form {
      .el-form-item {
        margin-bottom: 20px;
        
        .el-form-item__label {
          font-size: 13px;
        }
      }
    }
  }

  .about-content {
    .system-info,
    .system-status,
    .links {
      margin-bottom: 32px;

      h4 {
        margin: 0 0 16px 0;
        color: var(--el-text-color-primary);
      }

      p {
        margin: 8px 0;
        color: var(--el-text-color-regular);
      }
    }

    .links {
      .el-link {
        margin-right: 16px;
        margin-bottom: 8px;
      }
    }
  }
}
</style>
