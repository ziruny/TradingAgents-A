<template>
  <div
    :class="[
      'glass-card',
      {
        'glass-card--hoverable': hoverable,
        'glass-card--loading': loading,
        'glass-card--collapsible': collapsible,
        'glass-card--collapsed': collapsed
      }
    ]"
    @click="handleClick"
  >
    <!-- 骨架屏加载状态 -->
    <div v-if="loading" class="glass-card__skeleton">
      <div class="glass-card__skeleton-header"></div>
      <div class="glass-card__skeleton-line"></div>
      <div class="glass-card__skeleton-line"></div>
      <div class="glass-card__skeleton-line glass-card__skeleton-line--short"></div>
    </div>
    
    <!-- 正常内容 -->
    <template v-else>
      <!-- 卡片头部 -->
      <div v-if="$slots.header || title" class="glass-card__header">
        <div class="glass-card__title">
          <slot name="header">
            {{ title }}
          </slot>
        </div>
        
        <!-- 折叠按钮 -->
        <button
          v-if="collapsible"
          class="glass-card__collapse-btn"
          @click.stop="toggleCollapse"
        >
          <el-icon :class="{ 'is-rotated': !collapsed }">
            <ArrowDown />
          </el-icon>
        </button>
        
        <!-- 额外操作 -->
        <div v-if="$slots.extra" class="glass-card__extra">
          <slot name="extra" />
        </div>
      </div>
      
      <!-- 卡片内容 -->
      <div v-show="!collapsed" class="glass-card__body">
        <slot />
      </div>
      
      <!-- 卡片底部 -->
      <div v-if="$slots.footer" v-show="!collapsed" class="glass-card__footer">
        <slot name="footer" />
      </div>
    </template>
    
    <!-- 毛玻璃效果层 -->
    <div class="glass-card__glass"></div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { ArrowDown } from '@element-plus/icons-vue'

/**
 * 毛玻璃卡片组件
 * 支持毛玻璃效果、悬停上浮动画、骨架屏加载、展开/收起
 */

interface Props {
  /** 卡片标题 */
  title?: string
  /** 是否可悬停（显示上浮动画） */
  hoverable?: boolean
  /** 是否加载中（显示骨架屏） */
  loading?: boolean
  /** 是否可折叠 */
  collapsible?: boolean
  /** 默认是否折叠 */
  defaultCollapsed?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  hoverable: false,
  loading: false,
  collapsible: false,
  defaultCollapsed: false
})

const emit = defineEmits<{
  click: [event: MouseEvent]
  collapse: [collapsed: boolean]
}>()

// 折叠状态
const collapsed = ref(props.defaultCollapsed)

const handleClick = (event: MouseEvent) => {
  if (!props.collapsible) {
    emit('click', event)
  }
}

const toggleCollapse = () => {
  collapsed.value = !collapsed.value
  emit('collapse', collapsed.value)
}
</script>

<style scoped lang="scss">
@import '@/styles/variables/index.scss';
@import '@/styles/mixins/responsive';

.glass-card {
  position: relative;
  padding: $spacing-6;
  border-radius: $radius-xl;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  box-shadow: $shadow-base;
  overflow: hidden;
  transition: all $duration-base $ease-in-out;
  
  // 毛玻璃效果层
  &__glass {
    position: absolute;
    inset: 0;
    background: var(--glass-bg);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    opacity: 0.8;
    z-index: 0;
    pointer-events: none;
  }
  
  // 确保内容在毛玻璃层之上
  &__header,
  &__body,
  &__footer,
  &__skeleton {
    position: relative;
    z-index: 1;
  }
  
  // ============================================
  // 头部
  // ============================================
  
  &__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: $spacing-4;
    padding-bottom: $spacing-4;
    border-bottom: 1px solid var(--border-color);
  }
  
  &__title {
    font-size: $font-size-lg;
    font-weight: $font-weight-semibold;
    color: var(--text-primary);
  }
  
  &__extra {
    display: flex;
    align-items: center;
    gap: $spacing-2;
  }
  
  &__collapse-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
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
      transition: transform $duration-base $ease-in-out;
      
      &.is-rotated {
        transform: rotate(180deg);
      }
    }
  }
  
  // ============================================
  // 内容
  // ============================================
  
  &__body {
    color: var(--text-primary);
    line-height: $line-height-relaxed;
  }
  
  // ============================================
  // 底部
  // ============================================
  
  &__footer {
    margin-top: $spacing-4;
    padding-top: $spacing-4;
    border-top: 1px solid var(--border-color);
  }
  
  // ============================================
  // 骨架屏
  // ============================================
  
  &__skeleton {
    &-header {
      width: 40%;
      height: 24px;
      background: var(--skeleton-bg);
      border-radius: $radius-base;
      margin-bottom: $spacing-4;
      animation: skeleton-loading $duration-slow ease-in-out infinite;
    }
    
    &-line {
      width: 100%;
      height: 16px;
      background: var(--skeleton-bg);
      border-radius: $radius-base;
      margin-bottom: $spacing-3;
      animation: skeleton-loading $duration-slow ease-in-out infinite;
      
      &:nth-child(2) {
        animation-delay: 0.1s;
      }
      
      &:nth-child(3) {
        animation-delay: 0.2s;
      }
      
      &--short {
        width: 60%;
        animation-delay: 0.3s;
      }
    }
  }
  
  // ============================================
  // 状态样式
  // ============================================
  
  // 可悬停
  &--hoverable {
    cursor: pointer;
    
    &:hover {
      transform: translateY(-4px);
      box-shadow: $shadow-lg;
      border-color: var(--color-primary);
    }
    
    &:active {
      transform: translateY(-2px);
      box-shadow: $shadow-base;
    }
  }
  
  // 加载中
  &--loading {
    pointer-events: none;
  }
  
  // 可折叠
  &--collapsible {
    .glass-card__header {
      cursor: pointer;
      user-select: none;
    }
  }
  
  // 已折叠
  &--collapsed {
    .glass-card__body,
    .glass-card__footer {
      display: none;
    }
  }
  
  // ============================================
  // 响应式
  // ============================================
  
  @include mobile {
    padding: $spacing-4;
    
    &__header {
      margin-bottom: $spacing-3;
      padding-bottom: $spacing-3;
    }
    
    &__title {
      font-size: $font-size-base;
    }
  }
}

// 骨架屏加载动画
@keyframes skeleton-loading {
  0%, 100% {
    opacity: 1;
  }
  50% {
    opacity: 0.5;
  }
}

// 简化模式：增大间距
.simplified-mode {
  .glass-card {
    padding: $spacing-8;
    
    @include mobile {
      padding: $spacing-6;
    }
  }
}
</style>
