<template>
  <div
    :class="[
      'loading-spinner',
      `loading-spinner--${size}`,
      `loading-spinner--${variant}`
    ]"
  >
    <div class="loading-spinner__circle"></div>
  </div>
</template>

<script setup lang="ts">
/**
 * 加载旋转组件
 * 支持不同尺寸和颜色
 */

interface Props {
  /** 尺寸 */
  size?: 'small' | 'medium' | 'large'
  /** 变体：primary（主色）、secondary（辅助色）、white（白色） */
  variant?: 'primary' | 'secondary' | 'white'
}

withDefaults(defineProps<Props>(), {
  size: 'medium',
  variant: 'primary'
})
</script>

<style scoped lang="scss">
@import '@/styles/variables/index.scss';

.loading-spinner {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  
  &__circle {
    border-radius: $radius-full;
    border-style: solid;
    border-color: transparent;
    animation: spin $duration-slow linear infinite;
  }
  
  // ============================================
  // 尺寸样式
  // ============================================
  
  &--small {
    width: 16px;
    height: 16px;
    
    .loading-spinner__circle {
      width: 16px;
      height: 16px;
      border-width: 2px;
    }
  }
  
  &--medium {
    width: 24px;
    height: 24px;
    
    .loading-spinner__circle {
      width: 24px;
      height: 24px;
      border-width: 3px;
    }
  }
  
  &--large {
    width: 32px;
    height: 32px;
    
    .loading-spinner__circle {
      width: 32px;
      height: 32px;
      border-width: 4px;
    }
  }
  
  // ============================================
  // 变体样式
  // ============================================
  
  &--primary {
    .loading-spinner__circle {
      border-top-color: var(--color-primary);
      border-right-color: var(--color-primary);
    }
  }
  
  &--secondary {
    .loading-spinner__circle {
      border-top-color: var(--color-secondary);
      border-right-color: var(--color-secondary);
    }
  }
  
  &--white {
    .loading-spinner__circle {
      border-top-color: white;
      border-right-color: white;
    }
  }
}

// 旋转动画
@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}
</style>
