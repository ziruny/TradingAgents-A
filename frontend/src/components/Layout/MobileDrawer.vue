<template>
  <Transition name="fade">
    <div
      v-if="visible"
      class="mobile-drawer__overlay"
      @click="handleClose"
    />
  </Transition>

  <Transition name="slide">
    <aside
      v-if="visible"
      class="mobile-drawer"
      @touchstart="handleTouchStart"
      @touchmove="handleTouchMove"
      @touchend="handleTouchEnd"
    >
      <div class="mobile-drawer__header">
        <div class="mobile-drawer__logo">
          <img src="/logo.svg" alt="Logo" class="mobile-drawer__logo-image" />
          <span class="mobile-drawer__logo-text">TradingAgents-A</span>
        </div>
        <button class="mobile-drawer__close" @click="handleClose">
          <el-icon><Close /></el-icon>
        </button>
      </div>

      <div v-if="isAuthenticated" class="mobile-drawer__user">
        <el-avatar :size="48" :src="userAvatar">
          {{ userName?.charAt(0) }}
        </el-avatar>
        <div class="mobile-drawer__user-info">
          <div class="mobile-drawer__username">{{ userName }}</div>
          <div class="mobile-drawer__user-email">{{ userEmail }}</div>
        </div>
      </div>

      <el-menu
        :default-active="currentRoute"
        :router="true"
        class="mobile-drawer__menu"
        @select="handleClose"
      >
        <SidebarMenuNode
          v-for="item in menuStore.menuTree"
          :key="item.index"
          :node="item"
          :icons="iconResolver"
        />
      </el-menu>

      <div class="mobile-drawer__footer">
        <GlowButton
          v-if="!isAuthenticated"
          variant="primary"
          size="large"
          style="width: 100%"
          @click="goLogin"
        >
          登录
        </GlowButton>
        <GlowButton
          v-else
          variant="outline"
          size="large"
          style="width: 100%"
          @click="handleLogout"
        >
          退出登录
        </GlowButton>
      </div>
    </aside>
  </Transition>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useMenuStore } from '@/stores/menu'
import {
  Close,
} from '@element-plus/icons-vue'
import GlowButton from '@/components/base/GlowButton.vue'
import SidebarMenuNode from './SidebarMenuNode.vue'
import { resolveIcon } from '@/utils/iconResolver'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const menuStore = useMenuStore()

const iconResolver = (name: string) => resolveIcon(name)

const currentRoute = computed(() => route.path)

interface Props {
  visible: boolean
}

const props = defineProps<Props>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
  close: []
}>()

const isAuthenticated = computed(() => authStore.isAuthenticated)
const userName = computed(() => authStore.user?.username || '用户')
const userEmail = computed(() => authStore.user?.email || '')
const userAvatar = computed(() => authStore.user?.avatar || '')

let touchStartX = 0
let touchStartY = 0

const handleTouchStart = (e: TouchEvent) => {
  touchStartX = e.touches[0].clientX
  touchStartY = e.touches[0].clientY
}

const handleTouchMove = (e: TouchEvent) => {
  const touchCurrentX = e.touches[0].clientX
  const touchCurrentY = e.touches[0].clientY
  const deltaX = touchCurrentX - touchStartX
  const deltaY = Math.abs(touchCurrentY - touchStartY)

  if (deltaX < -50 && deltaY < Math.abs(deltaX)) {
    handleClose()
  }
}

const handleTouchEnd = () => {
  touchStartX = 0
  touchStartY = 0
}

const handleClose = () => {
  emit('update:visible', false)
  emit('close')
}

const goLogin = () => {
  handleClose()
  router.push('/login')
}

const handleLogout = () => {
  authStore.logout()
  handleClose()
  router.push('/login')
}

onMounted(() => {
  if (menuStore.menuTree.length === 0) {
    menuStore.fetchUserMenus()
  }
})
</script>

<style scoped lang="scss">
@import '@/styles/variables/index.scss';

.mobile-drawer {
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  width: 280px;
  max-width: 80vw;
  background: var(--bg-sidebar);
  box-shadow: $shadow-xl;
  z-index: 2000;
  display: flex;
  flex-direction: column;
  overflow-y: auto;

  &__overlay {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.5);
    z-index: 1999;
  }

  &__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: $spacing-4;
    border-bottom: 1px solid var(--border-color);
  }

  &__logo {
    display: flex;
    align-items: center;
    gap: $spacing-2;

    &-image {
      width: 32px;
      height: 32px;
    }

    &-text {
      font-size: $font-size-lg;
      font-weight: $font-weight-bold;
      background: $gradient-primary;
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
  }

  &__close {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 36px;
    height: 36px;
    padding: 0;
    border: none;
    background: transparent;
    color: var(--text-secondary);
    cursor: pointer;
    border-radius: $radius-base;
    transition: all $duration-fast $ease-in-out;

    &:hover {
      background: var(--bg-secondary);
      color: var(--text-primary);
    }

    .el-icon {
      font-size: 20px;
    }
  }

  &__user {
    display: flex;
    align-items: center;
    gap: $spacing-3;
    padding: $spacing-4;
    border-bottom: 1px solid var(--border-color);

    &-info {
      display: flex;
      flex-direction: column;
      gap: $spacing-1;
    }

    &-name {
      font-size: $font-size-base;
      font-weight: $font-weight-medium;
      color: var(--text-primary);
    }

    &-email {
      font-size: $font-size-sm;
      color: var(--text-tertiary);
    }
  }

  &__menu {
    flex: 1;
    border-right: none;
  }

  &__footer {
    padding: $spacing-4;
    border-top: 1px solid var(--border-color);
  }
}
</style>
