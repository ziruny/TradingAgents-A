<template>
  <div class="login-page">
    <div class="login-shell">
      <div class="brand-panel">
        <div class="brand-top">
          <img src="/logo.svg" alt="智投罗盘" class="logo" />
          <div class="brand-text">
            <h1 class="title">智投罗盘</h1>
            <p class="subtitle">智能投资分析平台</p>
          </div>
        </div>

        <div class="brand-toggle" v-if="isMobile">
          <el-button link type="primary" @click="showBrandBullets = !showBrandBullets">
            {{ showBrandBullets ? '收起平台特点' : '查看平台特点' }}
          </el-button>
        </div>

        <div class="brand-bullets" v-show="!isMobile || showBrandBullets">
          <div class="bullet">
            <div class="bullet-title">更清晰的分析流程</div>
            <div class="bullet-desc">从行情到研究到风险提示，结构化展示关键结论。</div>
          </div>
          <div class="bullet">
            <div class="bullet-title">配置即生效</div>
            <div class="bullet-desc">市场校验规则、模型与数据源配置统一管理。</div>
          </div>
          <div class="bullet">
            <div class="bullet-title">专注学习与研究</div>
            <div class="bullet-desc">数据与结论仅用于学习交流，不构成投资建议。</div>
          </div>
        </div>

        <div class="brand-footer">
          <div class="brand-meta">&copy; 2026 智投罗盘</div>
        </div>
      </div>

      <div class="form-panel">
        <el-card class="login-card" shadow="always">
          <div class="card-brand" v-if="isMobile">
            <img src="/logo.svg" alt="智投罗盘" class="card-brand__logo" />
            <div class="card-brand__text">
              <div class="card-brand__title">智投罗盘</div>
              <div class="card-brand__subtitle">智能投资分析平台</div>
            </div>
          </div>

          <div class="card-header">
            <div class="card-title">欢迎回来</div>
            <div class="card-subtitle">登录以继续使用系统</div>
          </div>

          <el-form
            :model="loginForm"
            :rules="loginRules"
            ref="loginFormRef"
            label-position="top"
            size="large"
          >
            <el-form-item label="用户名" prop="username">
              <el-input
                v-model="loginForm.username"
                placeholder="请输入用户名"
                :prefix-icon="User"
                autocomplete="username"
                @keyup.enter="handleLogin"
              />
            </el-form-item>

            <el-form-item label="密码" prop="password">
              <el-input
                v-model="loginForm.password"
                type="password"
                placeholder="请输入密码"
                :prefix-icon="Lock"
                show-password
                autocomplete="current-password"
                @keyup.enter="handleLogin"
              />
            </el-form-item>

            <el-form-item>
              <div class="form-options">
                <el-checkbox v-model="loginForm.rememberMe">记住我</el-checkbox>
                <el-button link type="primary" @click="showDefaultAccount = !showDefaultAccount">
                  {{ showDefaultAccount ? '隐藏提示' : '查看默认账号' }}
                </el-button>
              </div>
              <div v-if="showDefaultAccount" class="login-tip">
                <el-alert
                  type="info"
                  show-icon
                  :closable="false"
                  title="测试账号：test / test123"
                  description="交流联系邮箱：28770943@qq.com"
                />
              </div>
            </el-form-item>

            <el-form-item>
              <el-button
                type="primary"
                size="large"
                style="width: 100%"
                :loading="loginLoading"
                @click="handleLogin"
              >
                登录
              </el-button>
            </el-form-item>

            <div class="policy-text">
              本平台内容仅用于学习研究娱乐，不构成任何投资建议！
            </div>
          </el-form>
        </el-card>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { User, Lock } from '@element-plus/icons-vue'

const router = useRouter()
const authStore = useAuthStore()

const loginFormRef = ref()
const loginLoading = ref(false)
const showDefaultAccount = ref(false)
const showBrandBullets = ref(false)
const isMobile = ref(false)

let mobileMql: MediaQueryList | null = null

onMounted(() => {
  if (typeof window === 'undefined' || !window.matchMedia) return
  mobileMql = window.matchMedia('(max-width: 900px)')

  const update = () => {
    isMobile.value = !!mobileMql?.matches
    if (!isMobile.value) {
      showBrandBullets.value = false
    }
  }

  update()

  if (mobileMql.addEventListener) {
    mobileMql.addEventListener('change', update)
  } else {
    // @ts-expect-error legacy Safari
    mobileMql.addListener(update)
  }
})

onUnmounted(() => {
  if (!mobileMql) return
  const update = () => {
    isMobile.value = !!mobileMql?.matches
  }
  if (mobileMql.removeEventListener) {
    mobileMql.removeEventListener('change', update)
  } else {
    // @ts-expect-error legacy Safari
    mobileMql.removeListener(update)
  }
  mobileMql = null
})

const loginForm = reactive({
  username: '',
  password: '',
  rememberMe: false
})

const loginRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码长度不能少于6位', trigger: 'blur' }
  ]
}

const handleLogin = async () => {
  // 防止重复提交
  if (loginLoading.value) {
    console.log('⏭️ 登录请求进行中，跳过重复点击')
    return
  }

  try {
    await loginFormRef.value.validate()

    loginLoading.value = true
    console.log('🔐 开始登录流程...')

    // 调用真实的登录API
    const success = await authStore.login({
      username: loginForm.username,
      password: loginForm.password
    })

    if (success) {
      console.log('✅ 登录成功')
      ElMessage.success('登录成功')

      // 跳转到重定向路径或仪表板
      const redirectPath = authStore.getAndClearRedirectPath()
      console.log('🔄 重定向到:', redirectPath)
      router.push(redirectPath)
    } else {
      ElMessage.error('用户名或密码错误')
    }

  } catch (error) {
    console.error('登录失败:', error)
    // 只有在不是表单验证错误时才显示错误消息
    if ((error as any)?.message && !(error as any).message.includes('validate')) {
      ElMessage.error('登录失败，请重试')
    }
  } finally {
    loginLoading.value = false
  }
}


</script>

<style lang="scss" scoped>
.login-page {
  min-height: 100vh;
  min-height: 100svh;
  background:
    radial-gradient(1200px 600px at 10% 10%, rgba(99, 102, 241, 0.35), transparent 60%),
    radial-gradient(900px 500px at 90% 20%, rgba(16, 185, 129, 0.22), transparent 55%),
    linear-gradient(135deg, #0f172a 0%, #111827 55%, #0b1220 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  padding-bottom: calc(24px + env(safe-area-inset-bottom));
}


.login-shell {
  width: 100%;
  max-width: 980px;
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  gap: 18px;
}

.brand-panel {
  border-radius: 18px;
  padding: 28px;
  color: rgba(255, 255, 255, 0.92);
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.10), rgba(255, 255, 255, 0.06));
  border: 1px solid rgba(255, 255, 255, 0.10);
  backdrop-filter: blur(10px);
  display: flex;
  flex-direction: column;
  min-height: 420px;
}

.brand-top {
  display: flex;
  align-items: center;
  gap: 14px;
}

.logo {
  width: 56px;
  height: 56px;
}

.brand-text {
  .title {
    font-size: 28px;
    font-weight: 700;
    margin: 0;
    letter-spacing: 0.2px;
    color: rgba(255, 255, 255, 0.96);
  }

  .subtitle {
    margin: 6px 0 0;
    font-size: 14px;
    opacity: 0.85;
  }
}

.brand-bullets {
  margin-top: 22px;
  display: grid;
  gap: 12px;
}

.brand-toggle {
  margin-top: 12px;
}

.bullet {
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.bullet-title {
  font-weight: 600;
  font-size: 14px;
}

.bullet-desc {
  margin-top: 6px;
  font-size: 13px;
  opacity: 0.85;
  line-height: 1.5;
}

.brand-footer {
  margin-top: auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 18px;
  opacity: 0.8;
}

.brand-meta {
  font-size: 12px;
}

.form-panel {
  display: flex;
  align-items: center;
  justify-content: center;
}

.login-card {
  width: 100%;
  max-width: 420px;
  border-radius: 16px;

  .card-brand {
    display: flex;
    align-items: center;
    gap: 12px;
    padding-bottom: 14px;
    margin-bottom: 14px;
    border-bottom: 1px solid var(--el-border-color-lighter);
  }

  .card-brand__logo {
    width: 40px;
    height: 40px;
    flex: 0 0 auto;
  }

  .card-brand__title {
    font-size: 16px;
    font-weight: 800;
    color: var(--el-text-color-primary);
    line-height: 1.15;
  }

  .card-brand__subtitle {
    margin-top: 4px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
    line-height: 1.4;
  }

  .card-header {
    margin-bottom: 18px;
  }

  .card-title {
    font-size: 18px;
    font-weight: 700;
    color: var(--el-text-color-primary);
  }

  .card-subtitle {
    margin-top: 6px;
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }

  .form-options {
    display: flex;
    justify-content: space-between;
    align-items: center;
    width: 100%;
    margin-bottom: 10px;
  }

  .login-tip {
    width: 100%;
  }

  .policy-text {
    margin-top: 10px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
    line-height: 1.6;
  }
}

@media (max-width: 900px) {
  .login-shell {
    grid-template-columns: 1fr;
    max-width: 520px;
  }

  .brand-panel {
    min-height: auto;
  }

  .brand-top {
    display: none;
  }

  .form-panel {
    order: 1;
    align-items: stretch;
  }

  .brand-panel {
    order: 2;
  }
}

@media (max-width: 600px) {
  .login-page {
    align-items: center;
    padding: 14px;
    padding-top: calc(14px + env(safe-area-inset-top));
    padding-bottom: calc(14px + env(safe-area-inset-bottom));
  }

  .login-shell {
    display: flex;
    flex-direction: column;
    gap: 12px;
    max-width: 520px;
  }

  .brand-panel {
    padding: 16px;
    border-radius: 16px;
  }

  .brand-bullets {
    margin-top: 12px;
  }

  .brand-footer {
    padding-top: 12px;
  }

  .login-card {
    max-width: 100%;
  }
}
</style>
