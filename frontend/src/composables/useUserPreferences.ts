// 前端 UI 重构 - 统一用户偏好管理 Composable

import { reactive, watch } from 'vue'
import { useTheme, type Theme } from './useTheme'
import { useFontScale, type FontScale } from './useFontScale'
import { useHighContrast } from './useHighContrast'
import { useSimplifiedMode } from './useSimplifiedMode'

export interface UserPreferences {
  theme: Theme
  fontScale: FontScale
  highContrast: boolean
  simplifiedMode: boolean
  animations: boolean
  hapticFeedback: boolean
}

/**
 * 统一用户偏好管理 Composable
 * 整合所有用户偏好设置，提供统一的管理接口
 */
export function useUserPreferences() {
  const { theme, loadTheme, toggleTheme, setTheme } = useTheme()
  const { fontScale, loadFontScale, setFontScale } = useFontScale()
  const { highContrast, loadHighContrast, toggleHighContrast } = useHighContrast()
  const { simplified, loadSimplifiedMode, toggleSimplifiedMode } = useSimplifiedMode()
  
  // 用户偏好设置对象
  const preferences = reactive<UserPreferences>({
    theme: theme.value,
    fontScale: fontScale.value,
    highContrast: highContrast.value,
    simplifiedMode: simplified.value,
    animations: true,
    hapticFeedback: true
  })
  
  /**
   * 加载所有偏好设置
   */
  const loadPreferences = () => {
    loadTheme()
    loadFontScale()
    loadHighContrast()
    loadSimplifiedMode()
    
    // 加载动画设置
    const animations = localStorage.getItem('animations')
    preferences.animations = animations !== 'false'
    
    // 加载触觉反馈设置
    const haptic = localStorage.getItem('hapticFeedback')
    preferences.hapticFeedback = haptic !== 'false'
    
    // 同步到 preferences 对象
    preferences.theme = theme.value
    preferences.fontScale = fontScale.value
    preferences.highContrast = highContrast.value
    preferences.simplifiedMode = simplified.value
  }
  
  /**
   * 保存偏好设置
   */
  const savePreferences = () => {
    localStorage.setItem('animations', String(preferences.animations))
    localStorage.setItem('hapticFeedback', String(preferences.hapticFeedback))
  }
  
  /**
   * 重置为默认设置
   */
  const resetPreferences = () => {
    preferences.theme = 'dark'
    preferences.fontScale = 'standard'
    preferences.highContrast = false
    preferences.simplifiedMode = false
    preferences.animations = true
    preferences.hapticFeedback = true
    
    setTheme('dark')
    setFontScale('standard')
    if (highContrast.value) {
      toggleHighContrast()
    }
    if (simplified.value) {
      toggleSimplifiedMode()
    }
    
    savePreferences()
  }
  
  /**
   * 导出偏好设置（用于备份）
   */
  const exportPreferences = (): string => {
    return JSON.stringify(preferences, null, 2)
  }
  
  /**
   * 导入偏好设置（用于恢复）
   */
  const importPreferences = (json: string) => {
    try {
      const imported = JSON.parse(json) as UserPreferences
      
      preferences.theme = imported.theme
      preferences.fontScale = imported.fontScale
      preferences.highContrast = imported.highContrast
      preferences.simplifiedMode = imported.simplifiedMode
      preferences.animations = imported.animations
      preferences.hapticFeedback = imported.hapticFeedback
      
      setTheme(imported.theme)
      setFontScale(imported.fontScale)
      
      if (imported.highContrast !== highContrast.value) {
        toggleHighContrast()
      }
      
      if (imported.simplifiedMode !== simplified.value) {
        toggleSimplifiedMode()
      }
      
      savePreferences()
      
      return true
    } catch (error) {
      console.error('导入偏好设置失败:', error)
      return false
    }
  }
  
  // 监听偏好变化，自动保存
  watch(preferences, () => {
    savePreferences()
  })
  
  return {
    preferences,
    loadPreferences,
    savePreferences,
    resetPreferences,
    exportPreferences,
    importPreferences,
    // 导出各个子功能的方法
    toggleTheme,
    setTheme,
    setFontScale,
    toggleHighContrast,
    toggleSimplifiedMode
  }
}
