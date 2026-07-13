<template>
  <nav
    :class="[
      'app-navbar',
      {
        'app-navbar--hidden': isHidden,
        'app-navbar--scrolled': isScrolled
      }
    ]"
  >
    <div class="app-navbar__container">
      <!-- Logo 区域 -->
      <div class="app-navbar__logo" @click="goHome">
        <img src="/logo.svg" alt="Logo" class="app-navbar__logo-image" />
        <span class="app-navbar__logo-text">TradingAgents-A</span>
      </div>

      <!-- 桌面端导航菜单 -->
      <div class="app-navbar__menu desktop-only">
        <router-link
          v-for="item in navItems"
          :key="item.index"
          :to="item.index"
          class="app-navbar__menu-item"
          active-class="app-navbar__menu-item--active"
        >
          <el-icon v-if="item.icon"><component :is="iconResolver(item.icon)" /></el-icon>
          <span>{{ item.title }}</span>
        </router-link>
      </div>

      <!-- 右侧操作区 -->
      <div class="app-navbar__actions">
        <ThemeToggle />

        <el-dropdown v-if="isAuthenticated" trigger="click" @command="handleUserCommand">
          <div class="app-navbar__user">
            <el-avatar :size="32" :src="userAvatar">
              {{ userName?.charAt(0) }}
            </el-avatar>
            <span class="app-navbar__username desktop-only">{{ userName }}</span>
            <el-icon class="desktop-only"><ArrowDown /></el-icon>
          </div>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="profile">
                <el-icon><User /></el-icon>
                个人资料
              </el-dropdown-item>
              <el-dropdown-item command="settings">
                <el-icon><Setting /></el-icon>
                设置
              </el-dropdown-item>
              <el-dropdown-item divided command="logout">
                <el-icon><SwitchButton /></el-icon>
                退出登录
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>

        <GlowButton v-else size="small" @click="goLogin">
          登录
        </GlowButton>

        <button class="app-navbar__hamburger mobile-only" @click="toggleMobileMenu">
          <el-icon><Menu /></el-icon>
        </button>
      </div>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useMenuStore } from '@/stores/menu'
import {
  Menu,
  ArrowDown,
  User,
  Setting,
  SwitchButton,
} from '@element-plus/icons-vue'
import ThemeToggle from '@/components/base/ThemeToggle.vue'
import GlowButton from '@/components/base/GlowButton.vue'
import { resolveIcon } from '@/utils/iconResolver'

const router = useRouter()
const authStore = useAuthStore()
const menuStore = useMenuStore()

const iconResolver = (name: string) => resolveIcon(name)

const navItems = computed(() => {
  return menuStore.menuTree.filter(item => item.index && item.index !== '/settings')
})

const isAuthenticated = computed(() => authStore.isAuthenticated)
const userName = computed(() => authStore.user?.username || '用户')
const userAvatar = computed(() => authStore.user?.avatar || '')

const isScrolled = ref(false)
const isHidden = ref(false)
let lastScrollY = 0

const handleScroll = () => {
  const currentScrollY = window.scrollY
  isScrolled.value = currentScrollY > 10
  if (currentScrollY > lastScrollY && currentScrollY > 100) {
    isHidden.value = true
  } else {
    isHidden.value = false
  }
  lastScrollY = currentScrollY
}

const goHome = () => { router.push('/') }
const goLogin = () => { router.push('/login') }

const handleUserCommand = (command: string) => {
  switch (command) {
    case 'profile': router.push('/profile'); break
    case 'settings': router.push('/settings'); break
    case 'logout': authStore.logout(); router.push('/login'); break
  }
}

const toggleMobileMenu = () => { emit('toggleMobileMenu') }
const emit = defineEmits<{ toggleMobileMenu: [] }>()

onMounted(() => {
  window.addEventListener('scroll', handleScroll, { passive: true })
  if (menuStore.menuTree.length === 0) {
    menuStore.fetchUserMenus()
  }
})

onUnmounted(() => {
  window.removeEventListener('scroll', handleScroll)
})
</script>

<style scoped lang="scss">
@import '@/styles/variables/index.scss';
@import '@/styles/mixins/responsive';

.app-navbar {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 1000;
  background: var(--bg-navbar);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border-color);
  transition: transform $duration-base $ease-in-out,
              box-shadow $duration-base $ease-in-out;

  &__container {
    display: flex;
    align-items: center;
    justify-content: space-between;
    max-width: 1440px;
    margin: 0 auto;
    padding: $spacing-4 $spacing-6;

    @include mobile {
      padding: $spacing-3 $spacing-4;
    }
  }

  &__logo {
    display: flex;
    align-items: center;
    gap: $spacing-3;
    cursor: pointer;
    user-select: none;

    &-image {
      width: 32px;
      height: 32px;

      @include mobile {
        width: 28px;
        height: 28px;
      }
    }

    &-text {
      font-size: $font-size-xl;
      font-weight: $font-weight-bold;
      background: $gradient-primary;
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;

      @include mobile {
        font-size: $font-size-lg;
      }
    }
  }

  &__menu {
    display: flex;
    align-items: center;
    gap: $spacing-2;

    &-item {
      display: flex;
      align-items: center;
      gap: $spacing-2;
      padding: $spacing-2 $spacing-4;
      color: var(--text-secondary);
      font-size: $font-size-base;
      font-weight: $font-weight-medium;
      border-radius: $radius-lg;
      transition: all $duration-fast $ease-in-out;
      text-decoration: none;

      &:hover {
        color: var(--text-primary);
        background: var(--bg-secondary);
      }

      &--active {
        color: var(--color-primary);
        background: var(--bg-primary-light);
      }
    }
  }

  &__actions {
    display: flex;
    align-items: center;
    gap: $spacing-4;

    @include mobile {
      gap: $spacing-2;
    }
  }

  &__user {
    display: flex;
    align-items: center;
    gap: $spacing-2;
    padding: $spacing-2;
    cursor: pointer;
    border-radius: $radius-lg;
    transition: background $duration-fast $ease-in-out;

    &:hover {
      background: var(--bg-secondary);
    }
  }

  &__username {
    font-size: $font-size-sm;
    font-weight: $font-weight-medium;
    color: var(--text-primary);
    max-width: 100px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  &__hamburger {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 40px;
    height: 40px;
    padding: 0;
    border: none;
    background: transparent;
    color: var(--text-primary);
    cursor: pointer;
    border-radius: $radius-base;
    transition: background $duration-fast $ease-in-out;

    &:hover {
      background: var(--bg-secondary);
    }

    .el-icon {
      font-size: 24px;
    }
  }

  &--scrolled {
    box-shadow: $shadow-base;
  }

  &--hidden {
    transform: translateY(-100%);
  }
}

.simplified-mode {
  .app-navbar {
    &__container {
      padding: $spacing-5 $spacing-6;
    }

    &__logo-text {
      font-size: $font-size-2xl;
    }

    &__menu-item {
      padding: $spacing-3 $spacing-5;
      font-size: $font-size-lg;
    }
  }
}
</style>
