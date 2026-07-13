<template>
  <div class="header-actions">
    <!-- 全屏切换（桌面端显示，移动端进入"更多"） -->
    <el-tooltip content="全屏" placement="bottom" v-if="!isMobile">
      <el-button type="text" @click="toggleFullscreen" class="action-btn">
        <el-icon><FullScreen /></el-icon>
      </el-button>
    </el-tooltip>

    <!-- 通知 -->
    <el-tooltip content="通知" placement="bottom">
      <el-badge :value="unreadCount" :hidden="unreadCount === 0">
        <el-button type="text" @click="openDrawer" class="action-btn">
          <el-icon><Bell /></el-icon>
        </el-button>
      </el-badge>
    </el-tooltip>

    <!-- 更多（移动端） -->
    <el-dropdown v-if="isMobile" trigger="click" placement="bottom-end">
      <el-button type="text" class="action-btn">
        <el-icon><MoreFilled /></el-icon>
      </el-button>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item @click="toggleFullscreen">
            <el-icon><FullScreen /></el-icon>
            全屏
          </el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>

    <!-- 用户头像（PC端和移动端都显示，放在最右边） -->
    <el-dropdown trigger="click" @command="handleUserCommand" placement="bottom-end">
      <div class="user-avatar-btn">
        <el-avatar :size="32" :style="{ background: avatarBgColor }">
          {{ avatarText }}
        </el-avatar>
      </div>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item disabled>
            <div class="user-info-header">
              <div class="username">{{ userDisplayName }}</div>
              <div class="user-role">{{ userRole }}</div>
            </div>
          </el-dropdown-item>
          <el-dropdown-item divided command="settings">
            <el-icon><Setting /></el-icon>
            设置
          </el-dropdown-item>
          <el-dropdown-item command="logout">
            <el-icon><SwitchButton /></el-icon>
            退出登录
          </el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>

    <!-- 通知抽屉（方案B） -->
    <el-drawer 
      v-model="drawerVisible" 
      direction="rtl" 
      size="360px" 
      :with-header="true" 
      title="消息中心"
      :modal="true"
      :append-to-body="true"
      :z-index="2000"
    >
      <div class="notif-toolbar">
        <el-segmented v-model="filter" :options="[{label: '全部', value: 'all'}, {label: '未读', value: 'unread'}]" size="small" />
        <el-button size="small" text type="primary" @click="onMarkAllRead" :disabled="unreadCount===0">全部已读</el-button>
      </div>
      <el-scrollbar max-height="calc(100vh - 160px)">
        <el-empty v-if="items.length===0" description="暂无通知" />
        <div v-else class="notif-list">
          <div v-for="n in items" :key="n.id" class="notif-item" :class="{unread: n.status==='unread'}">
            <div class="row">
              <el-tag :type="tagType(n.type)" size="small">{{ typeLabel(n.type) }}</el-tag>
              <span class="time">{{ toLocal(n.created_at) }}</span>
            </div>
            <div class="title" @click="go(n)">{{ n.title }}</div>
            <div class="content" v-if="n.content">{{ n.content }}</div>
            <div class="ops">
              <el-button size="small" text type="primary" @click="go(n)" :disabled="!n.link">查看</el-button>
              <el-button size="small" text @click="onMarkRead(n)" v-if="n.status==='unread'">标记已读</el-button>
            </div>
          </div>
        </div>
      </el-scrollbar>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useWindowSize } from '@vueuse/core'
import { ElMessage } from 'element-plus'
import { useAppStore } from '@/stores/app'
import { useNotificationStore } from '@/stores/notifications'
import { useAuthStore } from '@/stores/auth'
import { storeToRefs } from 'pinia'
import {
  FullScreen,
  Bell,
  MoreFilled,
  User,
  Setting,
  SwitchButton
} from '@element-plus/icons-vue'

const router = useRouter()
const appStore = useAppStore()
const authStore = useAuthStore()
const notifStore = useNotificationStore()
const { unreadCount, items } = storeToRefs(notifStore)
const drawerVisible = ref(false)
const filter = ref<'all' | 'unread'>('all')
let timerCount: any = null
let timerList: any = null

const { width } = useWindowSize()
const isMobile = computed(() => width.value < 768)

// 用户信息
const userDisplayName = computed(() => authStore.user?.username || '未登录')
const userRole = computed(() => {
  if (!authStore.user) return '未登录'
  return '用户'
})

// 生成头像文字（用户名首字母）
const avatarText = computed(() => {
  const username = userDisplayName.value
  if (!username || username === '未登录') return '?'
  // 取用户名的第一个字符（支持中文和英文）
  return username.charAt(0).toUpperCase()
})

// 生成头像背景色（根据用户名生成固定颜色）
const avatarBgColor = computed(() => {
  const username = userDisplayName.value
  if (!username || username === '未登录') return '#909399'
  
  // 根据用户名生成哈希值
  let hash = 0
  for (let i = 0; i < username.length; i++) {
    hash = username.charCodeAt(i) + ((hash << 5) - hash)
  }
  
  // TradingAgents-CN 用户头像配色
  const colors = [
    '#1E3A5F', // 品牌深海军蓝
    '#22C55E', // 金融绿
    '#F59E0B', // 金橙色（持有/中性）
    '#EF4444', // 红色（卖出）
    '#8B5CF6', // 紫色
    '#3B82F6', // 蓝色（信息）
    '#EC4899', // 粉色
    '#F97316', // 橙色（警告）
  ]
  
  return colors[Math.abs(hash) % colors.length]
})

const toggleFullscreen = () => {
  if (document.fullscreenElement) document.exitFullscreen()
  else document.documentElement.requestFullscreen()
}

function openDrawer() {
  drawerVisible.value = true
  notifStore.loadList(filter.value)
}
function onMarkRead(n: any) { notifStore.markRead(n.id) }
function onMarkAllRead() { notifStore.markAllRead() }
function typeLabel(t: string) { return t === 'analysis' ? '分析' : t === 'alert' ? '预警' : '系统' }
function tagType(t: string) { return t === 'analysis' ? 'success' : t === 'alert' ? 'warning' : 'info' }
function toLocal(iso: string) { try { return new Date(iso).toLocaleString() } catch { return iso } }
function go(n: any) { if (n.link) window.open(n.link, '_blank') }

// 用户下拉菜单命令处理
const handleUserCommand = async (command: string) => {
  switch (command) {
    case 'settings':
      router.push('/settings')
      break
    case 'logout':
      await authStore.logout()
      ElMessage.success('已退出登录')
      router.push('/login')
      break
  }
}

onMounted(() => {
  notifStore.refreshUnreadCount()
  // 🔥 建立 WebSocket 连接（优先），失败自动降级到 SSE
  notifStore.connect()

  timerCount = setInterval(() => notifStore.refreshUnreadCount(), 30000)
  watch(drawerVisible, (v) => {
    if (v) {
      notifStore.loadList(filter.value)
      timerList = setInterval(() => notifStore.loadList(filter.value), 60000)
    } else if (timerList) {
      clearInterval(timerList)
      timerList = null
    }
  }, { immediate: true })
  watch(filter, () => { if (drawerVisible.value) notifStore.loadList(filter.value) })

  // token 变化时重连
  watch(() => authStore.token, () => {
    notifStore.connect()
  })
})

onUnmounted(() => {
  if (timerCount) clearInterval(timerCount)
  if (timerList) clearInterval(timerList)
  // 🔥 断开所有连接（WebSocket 和 SSE）
  notifStore.disconnect()
})
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.header-actions {
  display: flex;
  align-items: center;
  gap: 12px;

  --header-action-size: 40px;

  .action-btn {
    @include clay-icon-button(var(--header-action-size), $clay-radius-base);
    
    color: $clay-text-secondary-light;
    
    html.dark & {
      color: $clay-text-secondary-dark;
    }

    .el-icon { 
      font-size: 18px;
      transition: $clay-transition-fast;
    }
    
    &:hover .el-icon {
      color: $clay-text-primary-light;
      
      html.dark & {
        color: $clay-text-primary-dark;
      }
    }
  }
  
  // 通知徽章
  :deep(.el-badge) {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    line-height: 1;
    margin: 0;
    padding: 0;
    
    // 确保 Badge 容器不影响布局
    .el-badge__content {
      @include clay-raised('sm', 10px);
      background: $clay-danger;
      border: 2px solid $clay-bg-light-elevated;
      position: absolute;
      top: 0;
      right: 0;
      transform: translate(30%, -30%);
      
      html.dark & {
        border-color: $clay-bg-dark-elevated;
      }
    }
  }
  
  // 用户头像按钮
  .user-avatar-btn {
    @include clay-raised('sm', 50%);
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    width: var(--header-action-size);
    height: var(--header-action-size);
    
    :deep(.el-avatar) {
      width: 32px;
      height: 32px;
    }
    
    &:hover {
      @include clay-float(50%);
    }
    
    &:active {
      @include clay-inset('sm', 50%);
      transform: translateY(1px);
    }
  }
  
  // 用户信息头部（下拉菜单中）
  :deep(.user-info-header) {
    padding: 8px 0;
    
    .username {
      font-size: 14px;
      font-weight: 600;
      color: $clay-text-primary-light;
      margin-bottom: 4px;
      
      html.dark & {
        color: $clay-text-primary-dark;
      }
    }
    
    .user-role {
      font-size: 12px;
      color: $clay-text-secondary-light;
      
      html.dark & {
        color: $clay-text-secondary-dark;
      }
    }
  }
  
  // 下拉菜单样式
  :deep(.el-dropdown-menu) {
    @include clay-card(8px, $clay-radius-lg);
    border: none;
    
    .el-dropdown-menu__item {
      @include clay-base($clay-radius-base);
      margin: 4px 8px;
      padding: 10px 12px;
      color: $clay-text-secondary-light;
      
      html.dark & {
        color: $clay-text-secondary-dark;
      }
      
      &:hover {
        @include clay-raised('sm', $clay-radius-base);
        background: transparent;
        color: $clay-text-primary-light;
        
        html.dark & {
          color: $clay-text-primary-dark;
        }
      }
      
      &.is-disabled {
        opacity: 1;
        cursor: default;
        
        &:hover {
          box-shadow: none;
          transform: none;
        }
      }
      
      .el-icon {
        margin-right: 8px;
      }
    }
  }
}

/* 通知抽屉样式 */
.notif-toolbar { 
  display: flex; 
  align-items: center; 
  justify-content: space-between; 
  margin-bottom: 16px;
  padding: 0 4px;
  
  :deep(.el-segmented) {
    @include clay-raised('sm', $clay-radius-base);
    background: transparent;
    border: none;
    
    .el-segmented__item {
      @include clay-base($clay-radius-sm);
      color: $clay-text-secondary-light;
      
      html.dark & {
        color: $clay-text-secondary-dark;
      }
      
      &.is-selected {
        @include clay-inset('sm', $clay-radius-sm);
        background: rgba(74, 158, 255, 0.1);
        color: $clay-primary;
        
        html.dark & {
          background: rgba(74, 158, 255, 0.15);
        }
      }
    }
  }
  
  :deep(.el-button) {
    @include clay-button($clay-radius-sm);
    padding: 6px 12px;
    font-size: 12px;
  }
}

.notif-list { 
  display: flex; 
  flex-direction: column; 
  gap: 12px;
  padding: 0 4px;
}

.notif-item { 
  @include clay-card(12px, $clay-radius-base);
  border: none;
  position: relative;
  
  &.unread {
    @include clay-raised('sm', $clay-radius-base);
    
    &::before {
      content: '';
      position: absolute;
      left: 0;
      top: 50%;
      transform: translateY(-50%);
      width: 4px;
      height: 60%;
      background: $clay-primary;
      border-radius: 0 2px 2px 0;
    }
  }
  
  .row { 
    display: flex; 
    align-items: center; 
    justify-content: space-between; 
    font-size: 12px; 
    color: $clay-text-tertiary-light;
    margin-bottom: 8px;
    
    html.dark & {
      color: $clay-text-tertiary-dark;
    }
    
    :deep(.el-tag) {
      @include clay-raised('sm', $clay-radius-sm);
      border: none;
      
      &.el-tag--success {
        background: rgba(82, 196, 26, 0.1);
        color: $clay-success;
        
        html.dark & {
          background: rgba(82, 196, 26, 0.15);
        }
      }
      
      &.el-tag--warning {
        background: rgba(250, 140, 22, 0.1);
        color: $clay-warning;
        
        html.dark & {
          background: rgba(250, 140, 22, 0.15);
        }
      }
      
      &.el-tag--info {
        background: rgba(74, 158, 255, 0.1);
        color: $clay-info;
        
        html.dark & {
          background: rgba(74, 158, 255, 0.15);
        }
      }
    }
  }
  
  .title { 
    font-weight: 600;
    font-size: 14px;
    cursor: pointer; 
    margin-bottom: 6px;
    color: $clay-text-primary-light;
    transition: $clay-transition-fast;
    
    html.dark & {
      color: $clay-text-primary-dark;
    }
    
    &:hover {
      color: $clay-primary;
    }
  }
  
  .content { 
    font-size: 13px; 
    color: $clay-text-secondary-light;
    line-height: 1.5;
    
    html.dark & {
      color: $clay-text-secondary-dark;
    }
  }
  
  .ops { 
    display: flex; 
    gap: 8px; 
    margin-top: 10px;
    
    :deep(.el-button) {
      @include clay-button($clay-radius-sm);
      padding: 6px 12px;
      font-size: 12px;
      
      &.el-button--text.el-button--primary {
        background: transparent;
        color: $clay-primary;
        
        &:hover {
          @include clay-raised('sm', $clay-radius-sm);
        }
      }
      
      &.el-button--text:not(.el-button--primary) {
        background: transparent;
        color: $clay-text-secondary-light;
        
        html.dark & {
          color: $clay-text-secondary-dark;
        }
        
        &:hover {
          @include clay-raised('sm', $clay-radius-sm);
          color: $clay-text-primary-light;
          
          html.dark & {
            color: $clay-text-primary-dark;
          }
        }
      }
    }
  }
}

// 抽屉样式覆盖
:deep(.el-drawer) {
  @include clay-container($clay-radius-2xl);
  border-left: none;
  background: $clay-bg-light-elevated;
  
  html.dark & {
    background: $clay-bg-dark-elevated;
  }
  
  .el-drawer__header {
    padding: 20px;
    margin-bottom: 0;
    border-bottom: none;
    
    &::after {
      content: '';
      display: block;
      height: 1px;
      background: linear-gradient(
        90deg,
        rgba(0, 0, 0, 0.1) 0%,
        rgba(0, 0, 0, 0.05) 50%,
        rgba(0, 0, 0, 0.1) 100%
      );
      margin-top: 16px;
      
      html.dark & {
        background: linear-gradient(
          90deg,
          rgba(255, 255, 255, 0.1) 0%,
          rgba(255, 255, 255, 0.05) 50%,
          rgba(255, 255, 255, 0.1) 100%
        );
      }
    }
    
    .el-drawer__title {
      font-size: 18px;
      font-weight: 600;
      color: $clay-text-primary-light;
      
      html.dark & {
        color: $clay-text-primary-dark;
      }
    }
    
    .el-drawer__close-btn {
      @include clay-icon-button(32px, $clay-radius-base);
      
      .el-icon {
        color: $clay-text-secondary-light;
        
        html.dark & {
          color: $clay-text-secondary-dark;
        }
      }
    }
  }
  
  .el-drawer__body {
    padding: 20px;
    background: transparent;
  }
}

// 空状态样式
:deep(.el-empty) {
  padding: 40px 0;
  
  .el-empty__description {
    color: $clay-text-tertiary-light;
    
    html.dark & {
      color: $clay-text-tertiary-dark;
    }
  }
}

// 滚动条样式
:deep(.el-scrollbar) {
  .el-scrollbar__bar {
    .el-scrollbar__thumb {
      background: rgba(0, 0, 0, 0.1);
      border-radius: 4px;
      
      html.dark & {
        background: rgba(255, 255, 255, 0.1);
      }
      
      &:hover {
        background: rgba(0, 0, 0, 0.2);
        
        html.dark & {
          background: rgba(255, 255, 255, 0.2);
        }
      }
    }
  }
}
</style>
