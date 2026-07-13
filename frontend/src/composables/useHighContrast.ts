// 前端 UI 重构 - 高对比度模式 Composable

import { ref, watch, onMounted } from 'vue'

/**
 * 高对比度模式 Composable
 * 为视力较弱的用户提供高对比度显示
 */
export function useHighContrast() {
  const highContrast = ref(false)
  const previousTheme = ref<string>('dark')
  
  /**
   * 从本地存储加载高对比度设置
   */
  const loadHighContrast = () => {
    const saved = localStorage.getItem('highContrast')
    highContrast.value = saved === 'true'
    
    if (highContrast.value) {
      // 保存当前主题
      const currentTheme = document.documentElement.getAttribute('data-theme')
      if (currentTheme && currentTheme !== 'high-contrast') {
        previousTheme.value = currentTheme
      }
    }
    
    applyHighContrast(highContrast.value)
  }
  
  /**
   * 应用高对比度模式到 DOM
   */
  const applyHighContrast = (enabled: boolean) => {
    const root = document.documentElement
    
    if (enabled) {
      // 保存当前主题
      const currentTheme = root.getAttribute('data-theme')
      if (currentTheme && currentTheme !== 'high-contrast') {
        previousTheme.value = currentTheme
        localStorage.setItem('previousTheme', currentTheme)
      }
      // 应用高对比度主题
      root.setAttribute('data-theme', 'high-contrast')
    } else {
      // 恢复之前的主题
      const savedPreviousTheme = localStorage.getItem('previousTheme') || previousTheme.value || 'dark'
      root.setAttribute('data-theme', savedPreviousTheme)
    }
  }
  
  /**
   * 切换高对比度模式
   */
  const toggleHighContrast = () => {
    highContrast.value = !highContrast.value
  }
  
  /**
   * 启用高对比度模式
   */
  const enableHighContrast = () => {
    highContrast.value = true
  }
  
  /**
   * 禁用高对比度模式
   */
  const disableHighContrast = () => {
    highContrast.value = false
  }
  
  // 监听高对比度变化，保存到本地存储
  watch(highContrast, (enabled) => {
    localStorage.setItem('highContrast', String(enabled))
    applyHighContrast(enabled)
  })
  
  // 组件挂载时加载高对比度设置
  onMounted(() => {
    loadHighContrast()
  })
  
  return {
    highContrast,
    loadHighContrast,
    toggleHighContrast,
    enableHighContrast,
    disableHighContrast,
    applyHighContrast
  }
}
