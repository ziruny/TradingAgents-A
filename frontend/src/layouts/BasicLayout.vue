<template>
  <div class="basic-layout">
    <!-- 侧边栏 -->
    <aside
      class="sidebar"
      :class="{ collapsed: appStore.sidebarCollapsed }"
      :style="{ width: appStore.actualSidebarWidth + 'px' }"
    >
      <div class="sidebar-header">
        <div class="logo">
          <img src="/logo.svg" alt="智投罗盘" />
          <span v-show="!appStore.sidebarCollapsed" class="logo-text">
            智投罗盘
          </span>
        </div>
      </div>
      
      <nav class="sidebar-nav">
        <SidebarMenu />
      </nav>
    </aside>

    <!-- 点击蒙层：移动端展开时，点击空白处收起侧边栏 -->
    <div
      v-if="isMobile && !appStore.sidebarCollapsed"
      class="sidebar-overlay"
      @click="appStore.setSidebarCollapsed(true)"
    ></div>

    <!-- 主内容区 -->
    <div class="main-container" :style="{ marginLeft: (appStore.actualSidebarWidth + 40) + 'px' }" @click="handleMainClick">
      <!-- 顶部导航栏 -->
      <header class="header">
        <div class="header-inner">
          <div class="header-left">
            <el-button
              type="text"
              @click.stop="appStore.toggleSidebar()"
              class="sidebar-toggle"
            >
              <el-icon><Expand v-if="appStore.sidebarCollapsed" /><Fold v-else /></el-icon>
            </el-button>
            
            <!-- 主题切换 -->
            <el-tooltip content="切换主题" placement="bottom">
              <el-button
                type="text"
                @click="appStore.toggleTheme()"
                class="theme-toggle"
              >
                <el-icon>
                  <Sunny v-if="appStore.isDarkTheme" />
                  <Moon v-else />
                </el-icon>
              </el-button>
            </el-tooltip>
            
            <Breadcrumb />
          </div>
          
          <div class="header-right">
            <HeaderActions />
          </div>
        </div>
      </header>

      <!-- 页面内容 -->
      <main class="main-content">
        <div class="content-wrapper ta-container">
          <router-view v-slot="{ Component, route }">
            <transition
              :name="route.meta.transition || 'fade'"
              mode="out-in"
              appear
            >
              <keep-alive :include="keepAliveComponents">
                <component :is="Component" :key="route.fullPath" />
              </keep-alive>
            </transition>
          </router-view>
        </div>
      </main>

      <!-- 页脚 -->
      <footer class="footer">
        <div class="footer-inner">
          <AppFooter />
        </div>
      </footer>
    </div>

    <!-- 回到顶部 -->
    <el-backtop :right="40" :bottom="40" />
  </div>
</template>

<script setup lang="ts">
import { computed, onUnmounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useWindowSize } from '@vueuse/core'
import { useAppStore } from '@/stores/app'
import SidebarMenu from '@/components/Layout/SidebarMenu.vue'
import Breadcrumb from '@/components/Layout/Breadcrumb.vue'
import HeaderActions from '@/components/Layout/HeaderActions.vue'
import AppFooter from '@/components/Layout/AppFooter.vue'
import { Expand, Fold, Sunny, Moon } from '@element-plus/icons-vue'

const appStore = useAppStore()
const route = useRoute()
const { width } = useWindowSize()

// 需要缓存的组件
const keepAliveComponents = computed(() => [
  'Dashboard',
  'AnalysisHistory',
  'QueueManagement'
])

// 移动端判断
const isMobile = computed(() => width.value < 768)

const setBodyScrollLocked = (locked: boolean) => {
  if (typeof document === 'undefined') return
  const body = document.body
  if (!body) return

  if (locked) {
    if (!body.dataset.taPrevOverflow) {
      body.dataset.taPrevOverflow = body.style.overflow || ''
    }
    body.style.overflow = 'hidden'
    return
  }

  const prev = body.dataset.taPrevOverflow
  body.style.overflow = prev ?? ''
  delete body.dataset.taPrevOverflow
}

// 点击主内容时，若移动端且侧边栏已展开，则收起
const handleMainClick = () => {
  if (isMobile.value && !appStore.sidebarCollapsed) {
    appStore.setSidebarCollapsed(true)
  }
}

// 监听窗口大小变化：在小屏幕上自动折叠侧边栏
watch(width, (newWidth) => {
  if (newWidth < 768 && !appStore.sidebarCollapsed) {
    appStore.setSidebarCollapsed(true)
  }
})

// 路由变化时，移动端收起侧边栏
watch(() => route.fullPath, () => {
  if (isMobile.value) {
    appStore.setSidebarCollapsed(true)
  }
})

// 移动端侧边栏展开时锁定背景滚动
watch(
  () => [isMobile.value, appStore.sidebarCollapsed] as const,
  ([mobile, collapsed]) => {
    setBodyScrollLocked(Boolean(mobile && !collapsed))
  },
  { immediate: true }
)

onUnmounted(() => {
  setBodyScrollLocked(false)
})
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.basic-layout {
  min-height: 100vh;
  background: $clay-bg-light;
  
  html.dark & {
    background: $clay-bg-dark;
  }

  --layout-padding: 24px;
  --layout-padding-mobile: 16px;
  --layout-max-width: 100%; // 改为 100%，让内容充满可用空间
  --layout-gap: 20px; // 模块外边距
  --content-gap: 16px; // 侧边栏和主内容区之间的间距
}

.sidebar-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.35);
  backdrop-filter: $clay-blur-base;
  z-index: 950;
}

.sidebar {
  position: fixed;
  top: var(--layout-gap);
  left: var(--layout-gap);
  height: calc(100vh - var(--layout-gap) * 2);
  @include clay-container($clay-radius-2xl);
  border-right: none;
  transition:
    width 0.3s ease,
    transform 0.25s ease;
  z-index: 1000;
  display: flex;
  flex-direction: column;

  --sidebar-header-height: 60px;
  --sidebar-padding-x: 16px;
  --sidebar-section-padding-y: 12px;

  &.collapsed {
    width: 64px !important;
  }

  .sidebar-header {
    height: var(--sidebar-header-height);
    display: flex;
    align-items: center;
    padding: 0 var(--sidebar-padding-x);
    margin-bottom: 8px;

    .logo {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
      width: 100%;

      img {
        width: 32px;
        height: 32px;
        filter: drop-shadow(2px 2px 4px rgba(0, 0, 0, 0.1));
      }

      .logo-text {
        font-size: 18px;
        font-weight: 600;
        color: $clay-text-primary-light;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        
        html.dark & {
          color: $clay-text-primary-dark;
        }
      }
    }
  }

  .sidebar-nav {
    flex: 1;
    overflow-y: auto;
    padding: var(--sidebar-section-padding-y) 0;
    
    // 隐藏滚动条但保持滚动功能
    scrollbar-width: none; // Firefox
    -ms-overflow-style: none; // IE/Edge
    
    &::-webkit-scrollbar {
      display: none; // Chrome/Safari/Opera
    }
  }

  &.collapsed {
    .sidebar-header {
      padding: 0;
      justify-content: center;

      .logo {
        justify-content: center;
        gap: 0;
      }
    }
  }
}

.main-container {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  transition: margin-left 0.3s ease;
  // 左边距 = 侧边栏宽度 + 侧边栏左边距 + 侧边栏和内容区之间的间距
  margin-left: calc(var(--sidebar-width, 240px) + var(--layout-gap) * 2 + var(--content-gap));
  padding-top: var(--layout-gap);
  padding-right: var(--layout-gap);
  padding-bottom: var(--layout-gap);
}

.header {
  height: 60px;
  @include clay-raised('sm', $clay-radius-xl);
  background: $clay-bg-light-elevated;
  border-bottom: none;
  position: sticky;
  top: var(--layout-gap);
  z-index: 999;
  margin-bottom: var(--layout-gap);
  
  html.dark & {
    background: $clay-bg-dark-elevated;
  }

  .header-inner {
    height: 100%;
    max-width: var(--layout-max-width);
    margin: 0 auto;
    padding: 0 var(--layout-padding);
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .header-left {
    display: flex;
    align-items: center;
    gap: 16px;

    .sidebar-toggle,
    .theme-toggle {
      @include clay-icon-button(36px, $clay-radius-base);
      
      .el-icon {
        font-size: 18px;
        color: $clay-text-primary-light;
        
        html.dark & {
          color: $clay-text-primary-dark;
        }
      }
    }
  }

  .header-right {
    display: flex;
    align-items: center;
    gap: 16px;
  }
}

.main-content {
  flex: 1;
  min-height: 0;
  display: flex;
  justify-content: center;

  .content-wrapper {
    width: 100%;
    max-width: var(--layout-max-width);
  }
}

.footer {
  min-height: 60px;
  height: auto;
  @include clay-raised('sm', $clay-radius-xl);
  background: $clay-bg-light-elevated;
  border-top: none;
  margin-top: var(--layout-gap);
  
  html.dark & {
    background: $clay-bg-dark-elevated;
  }

  .footer-inner {
    height: auto;
    max-width: var(--layout-max-width);
    margin: 0 auto;
    padding: 0 var(--layout-padding);
    display: flex;
    align-items: center;
    justify-content: center;
  }
}

// 响应式设计
@media (max-width: 768px) {
  .sidebar {
    transform: translateX(-100%);
    top: 0;
    left: 0;
    height: 100vh;
    border-radius: 0;

    &:not(.collapsed) {
      transform: translateX(0);
      box-shadow: $clay-shadow-float;
    }
  }

  .main-container {
    margin-left: 0 !important;
    padding: 0;
  }

  .header {
    margin: 0;
    margin-bottom: 0;
    top: 0;
    border-radius: 0;
  }

  .main-content {
    padding: var(--layout-padding-mobile);
  }

  .header {
    .header-inner {
      padding: 0 var(--layout-padding-mobile);
    }

    .header-left {
      gap: 10px;
    }

    .header-right {
      gap: 10px;
    }

    :deep(.breadcrumb) {
      display: none;
    }
  }

  .footer {
    margin: 0;
    border-radius: 0;
    
    .footer-inner {
      padding: 8px var(--layout-padding-mobile);
    }
  }
}

// 路由过渡动画
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.slide-left-enter-active,
.slide-left-leave-active {
  transition: all 0.3s ease;
}

.slide-left-enter-from {
  transform: translateX(30px);
  opacity: 0;
}

.slide-left-leave-to {
  transform: translateX(-30px);
  opacity: 0;
}
</style>
