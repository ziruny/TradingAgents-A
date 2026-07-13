<!-- 前端 UI 重构 - 主题切换组件 -->
<template>
  <div class="theme-toggle">
    <el-button
      :icon="themeIcon"
      circle
      @click="handleToggle"
      :title="themeLabel"
      class="theme-toggle-btn"
    >
    </el-button>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useTheme } from '@/composables/useTheme'

// 使用主题管理 Composable
const { theme, toggleTheme } = useTheme()

// 计算主题图标
const themeIcon = computed(() => {
  switch (theme.value) {
    case 'dark':
      return 'Moon'
    case 'light':
      return 'Sunny'
    case 'auto':
      return 'Setting'
    default:
      return 'Moon'
  }
})

// 计算主题标签
const themeLabel = computed(() => {
  switch (theme.value) {
    case 'dark':
      return '暗色主题'
    case 'light':
      return '亮色主题'
    case 'auto':
      return '自动主题'
    default:
      return '暗色主题'
  }
})

// 处理主题切换
const handleToggle = () => {
  toggleTheme()
}
</script>

<style lang="scss" scoped>
@import '@/styles/variables/index.scss';

.theme-toggle {
  display: inline-flex;
  align-items: center;
  
  .theme-toggle-btn {
    transition: all $duration-fast $ease-in-out;
    
    &:hover {
      transform: scale(1.1);
    }
    
    &:active {
      transform: scale(0.95);
    }
  }
}
</style>
