<template>
  <button
    :class="[
      'glow-button',
      `glow-button--${variant}`,
      `glow-button--${size}`,
      {
        'glow-button--loading': loading,
        'glow-button--disabled': disabled,
        'glow-button--icon-only': iconOnly
      }
    ]"
    :disabled="disabled || loading"
    @click="handleClick"
  >
    <!-- 加载状态 -->
    <span v-if="loading" class="glow-button__loading">
      <LoadingSpinner :size="size === 'small' ? 'small' : 'medium'" />
    </span>
    
    <!-- 图标（左侧） - 支持插槽和 prop -->
    <span v-if="($slots['icon-left'] || icon) && !loading" class="glow-button__icon glow-button__icon--left">
      <slot name="icon-left">
        <component v-if="icon" :is="icon" />
      </slot>
    </span>
    
    <!-- 按钮文字 -->
    <span v-if="!iconOnly" class="glow-button__text">
      <slot />
    </span>
    
    <!-- 图标（右侧） - 支持插槽和 prop -->
    <span v-if="($slots['icon-right'] || iconRight) && !loading" class="glow-button__icon glow-button__icon--right">
      <slot name="icon-right">
        <component v-if="iconRight" :is="iconRight" />
      </slot>
    </span>
    
    <!-- 发光效果层 -->
    <span class="glow-button__glow"></span>
  </button>
</template>

<script setup lang="ts">
import type { Component } from 'vue'
import LoadingSpinner from './LoadingSpinner.vue'

/**
 * 发光按钮组件
 * 支持渐变背景、悬停发光效果、加载状态
 */

interface Props {
  /** 按钮变体：primary（主按钮）、secondary（次要按钮）、outline（边框按钮）、text（文字按钮） */
  variant?: 'primary' | 'secondary' | 'outline' | 'text'
  /** 按钮尺寸 */
  size?: 'small' | 'medium' | 'large'
  /** 左侧图标 */
  icon?: Component
  /** 右侧图标 */
  iconRight?: Component
  /** 是否仅显示图标（隐藏文字） */
  iconOnly?: boolean
  /** 是否加载中 */
  loading?: boolean
  /** 是否禁用 */
  disabled?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  variant: 'primary',
  size: 'medium',
  iconOnly: false,
  loading: false,
  disabled: false
})

const emit = defineEmits<{
  click: [event: MouseEvent]
}>()

const handleClick = (event: MouseEvent) => {
  if (!props.disabled && !props.loading) {
    emit('click', event)
  }
}
</script>

<style scoped lang="scss">
@import '@/styles/variables/index.scss';
@import '@/styles/mixins/responsive';

.glow-button {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: $spacing-2;
  padding: $spacing-3 $spacing-6;
  border: none;
  border-radius: $radius-lg;
  font-family: $font-family-base;
  font-size: $font-size-base;
  font-weight: $font-weight-medium;
  line-height: $line-height-normal;
  cursor: pointer;
  overflow: hidden;
  transition: all $duration-base $ease-in-out;
  user-select: none;
  
  // 文字渲染优化
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  text-rendering: optimizeLegibility;
  
  // 最小触摸区域（移动端）
  @include mobile {
    min-height: 44px;
    min-width: 44px;
  }
  
  // 禁用文字选择
  -webkit-tap-highlight-color: transparent;
  
  // 发光效果层
  &__glow {
    position: absolute;
    inset: 0;
    border-radius: inherit;
    opacity: 0;
    transition: opacity $duration-base $ease-in-out;
    pointer-events: none;
  }
  
  // 加载状态
  &__loading {
    display: flex;
    align-items: center;
    justify-content: center;
  }
  
  // 图标
  &__icon {
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.2em;
    
    &--left {
      margin-right: -$spacing-1;
    }
    
    &--right {
      margin-left: -$spacing-1;
    }
  }
  
  // 文字
  &__text {
    position: relative;
    z-index: 1;
  }
  
  // ============================================
  // 变体样式
  // ============================================
  
  // 主按钮（渐变背景）
  &--primary {
    background: $gradient-primary;
    color: white !important; // 强制白色文字
    box-shadow: $shadow-base;
    font-weight: $font-weight-semibold; // 增加字重
    text-shadow: 0 1px 2px rgba(0, 0, 0, 0.2); // 添加文字阴影增强可读性
    
    .glow-button__glow {
      background: $glow-primary;
    }
    
    // 确保所有子元素也是白色
    .glow-button__text,
    .glow-button__icon {
      color: white !important;
    }
    
    // 确保 el-icon 也是白色
    :deep(.el-icon) {
      color: white !important;
    }
    
    // 确保所有嵌套元素都是白色
    * {
      color: white !important;
    }
    
    &:hover:not(.glow-button--disabled):not(.glow-button--loading) {
      transform: translateY(-2px);
      box-shadow: $shadow-lg;
      
      .glow-button__glow {
        opacity: 1;
      }
    }
    
    &:active:not(.glow-button--disabled):not(.glow-button--loading) {
      transform: translateY(0);
      box-shadow: $shadow-base;
    }
  }
  
  // 次要按钮（渐变背景，不同颜色）
  &--secondary {
    background: $gradient-secondary;
    color: white !important; // 强制白色文字
    box-shadow: $shadow-base;
    font-weight: $font-weight-semibold; // 增加字重
    text-shadow: 0 1px 2px rgba(0, 0, 0, 0.2); // 添加文字阴影增强可读性
    
    .glow-button__glow {
      background: $glow-secondary;
    }
    
    // 确保所有子元素也是白色
    .glow-button__text,
    .glow-button__icon {
      color: white !important;
    }
    
    // 确保 el-icon 也是白色
    :deep(.el-icon) {
      color: white !important;
    }
    
    // 确保所有嵌套元素都是白色
    * {
      color: white !important;
    }
    
    &:hover:not(.glow-button--disabled):not(.glow-button--loading) {
      transform: translateY(-2px);
      box-shadow: $shadow-lg;
      
      .glow-button__glow {
        opacity: 1;
      }
    }
    
    &:active:not(.glow-button--disabled):not(.glow-button--loading) {
      transform: translateY(0);
      box-shadow: $shadow-base;
    }
  }
  
  // 边框按钮
  &--outline {
    background: white;
    color: var(--color-primary);
    border: 2px solid white;
    box-shadow: $shadow-base;
    
    .glow-button__glow {
      background: var(--color-primary);
      opacity: 0.1;
    }
    
    &:hover:not(.glow-button--disabled):not(.glow-button--loading) {
      background: var(--color-primary);
      color: white;
      border-color: var(--color-primary);
      transform: translateY(-2px);
      box-shadow: $shadow-lg;
      
      .glow-button__glow {
        opacity: 0;
      }
    }
    
    &:active:not(.glow-button--disabled):not(.glow-button--loading) {
      transform: translateY(0);
    }
  }
  
  // 文字按钮
  &--text {
    background: transparent;
    color: var(--text-primary);
    box-shadow: none;
    padding: $spacing-2 $spacing-4;
    
    .glow-button__glow {
      background: var(--bg-secondary);
    }
    
    &:hover:not(.glow-button--disabled):not(.glow-button--loading) {
      color: var(--color-primary);
      
      .glow-button__glow {
        opacity: 1;
      }
    }
  }
  
  // ============================================
  // 尺寸样式
  // ============================================
  
  &--small {
    padding: $spacing-2 $spacing-4;
    font-size: $font-size-sm;
    border-radius: $radius-base;
    
    @include mobile {
      min-height: 36px;
      min-width: 36px;
    }
  }
  
  &--medium {
    padding: $spacing-3 $spacing-6;
    font-size: $font-size-base;
    
    @include mobile {
      min-height: 44px;
      min-width: 44px;
    }
  }
  
  &--large {
    padding: $spacing-4 $spacing-8;
    font-size: $font-size-lg;
    border-radius: $radius-xl;
    
    @include mobile {
      min-height: 48px;
      min-width: 48px;
    }
  }
  
  // ============================================
  // 状态样式
  // ============================================
  
  // 仅图标
  &--icon-only {
    padding: $spacing-3;
    
    &.glow-button--small {
      padding: $spacing-2;
    }
    
    &.glow-button--large {
      padding: $spacing-4;
    }
  }
  
  // 加载中
  &--loading {
    cursor: not-allowed;
    opacity: 0.7;
    
    .glow-button__text {
      visibility: hidden;
    }
  }
  
  // 禁用
  &--disabled {
    cursor: not-allowed;
    opacity: 0.5;
    
    &:hover {
      transform: none;
      box-shadow: none;
    }
  }
}

// 简化模式：增大按钮尺寸
.simplified-mode {
  .glow-button {
    min-height: 48px;
    min-width: 48px;
    font-size: calc(#{$font-size-lg} * var(--font-scale, 1));
    
    &--small {
      min-height: 40px;
      min-width: 40px;
    }
    
    &--large {
      min-height: 56px;
      min-width: 56px;
    }
  }
}
</style>
