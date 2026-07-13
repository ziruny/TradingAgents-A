// 前端 UI 重构 - 主题管理 Composable

import { ref, watch, onMounted } from 'vue'

export type Theme = 'dark' | 'light' | 'auto'

/**
 * 主题管理 Composable
 * 提供主题切换、持久化和系统主题跟随功能
 */
export function useTheme() {
  const theme = ref<Theme>('dark')
  
  /**
   * 从本地存储加载主题
   */
  const loadTheme = () => {
    const saved = localStorage.getItem('theme') as Theme
    theme.value = saved || 'dark'
    applyTheme(theme.value)
  }
  
  /**
   * 应用主题到 DOM
   */
  const applyTheme = (newTheme: Theme) => {
    const root = document.documentElement
    
    if (newTheme === 'auto') {
      // 跟随系统主题
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
      root.setAttribute('data-theme', prefersDark ? 'dark' : 'light')
    } else {
      root.setAttribute('data-theme', newTheme)
    }
  }
  
  /**
   * 切换主题（循环切换：dark -> light -> auto -> dark）
   */
  const toggleTheme = () => {
    const themes: Theme[] = ['dark', 'light', 'auto']
    const currentIndex = themes.indexOf(theme.value)
    theme.value = themes[(currentIndex + 1) % themes.length]
  }
  
  /**
   * 设置指定主题
   */
  const setTheme = (newTheme: Theme) => {
    theme.value = newTheme
  }
  
  /**
   * 监听系统主题变化
   */
  const watchSystemTheme = () => {
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
    mediaQuery.addEventListener('change', (e) => {
      if (theme.value === 'auto') {
        const root = document.documentElement
        root.setAttribute('data-theme', e.matches ? 'dark' : 'light')
      }
    })
  }
  
  // 监听主题变化，保存到本地存储
  watch(theme, (newTheme) => {
    localStorage.setItem('theme', newTheme)
    applyTheme(newTheme)
  })
  
  // 组件挂载时加载主题
  onMounted(() => {
    loadTheme()
    watchSystemTheme()
  })
  
  return {
    theme,
    loadTheme,
    toggleTheme,
    setTheme,
    applyTheme
  }
}
