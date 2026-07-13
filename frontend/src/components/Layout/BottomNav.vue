<template>
  <nav class="bottom-nav">
    <router-link
      v-for="item in navItems"
      :key="item.path"
      :to="item.path"
      class="bottom-nav__item"
      active-class="bottom-nav__item--active"
    >
      <el-icon class="bottom-nav__icon">
        <component :is="item.icon" />
      </el-icon>
      <span class="bottom-nav__label">{{ item.label }}</span>
    </router-link>
  </nav>
</template>

<script setup lang="ts">
import {
  Odometer,
  ChatDotRound,
  Search,
  Setting
} from '@element-plus/icons-vue'

const navItems = [
  { path: '/dashboard', label: '首页', icon: Odometer },
  { path: '/hot-spot', label: '热点', icon: ChatDotRound },
  { path: '/research-assistant', label: '投研', icon: Search },
  { path: '/settings', label: '设置', icon: Setting },
]
</script>

<style scoped lang="scss">
@import '@/styles/variables/index.scss';
@import '@/styles/mixins/responsive';

.bottom-nav {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  z-index: 1000;
  display: none;
  background: var(--bg-navbar);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border-top: 1px solid var(--border-color);
  box-shadow: 0 -2px 8px rgba(0, 0, 0, 0.1);
  padding-bottom: env(safe-area-inset-bottom);

  @include mobile {
    display: flex;
  }

  &__item {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: $spacing-1;
    padding: $spacing-2 $spacing-1;
    min-height: 56px;
    color: var(--text-secondary);
    text-decoration: none;
    transition: all $duration-fast $ease-in-out;
    -webkit-tap-highlight-color: transparent;

    &:active {
      background: var(--bg-secondary);
    }

    &--active {
      color: var(--color-primary);

      .bottom-nav__icon {
        transform: scale(1.1);
      }

      .bottom-nav__label {
        font-weight: $font-weight-semibold;
      }
    }
  }

  &__icon {
    font-size: 24px;
    transition: transform $duration-fast $ease-in-out;
  }

  &__label {
    font-size: $font-size-xs;
    line-height: 1;
    text-align: center;
  }
}

.simplified-mode {
  .bottom-nav {
    &__item {
      min-height: 64px;
      padding: $spacing-3 $spacing-1;
    }

    &__icon {
      font-size: 28px;
    }

    &__label {
      font-size: $font-size-sm;
    }
  }
}
</style>
