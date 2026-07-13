// 前端 UI 重构 - 字体缩放 Composable

import { ref, watch, onMounted } from 'vue'

export type FontScale = 'standard' | 'comfortable' | 'large'

/**
 * 字体缩放 Composable
 * 提供字体大小调节功能，适配不同年龄段用户
 */
export function useFontScale() {
  const fontScale = ref<FontScale>('standard')
  
  /**
   * 从本地存储加载字体缩放设置
   */
  const loadFontScale = () => {
    const saved = localStorage.getItem('fontScale') as FontScale
    fontScale.value = saved || 'standard'
    applyFontScale(fontScale.value)
  }
  
  /**
   * 应用字体缩放到 DOM
   */
  const applyFontScale = (scale: FontScale) => {
    const root = document.documentElement
    root.setAttribute('data-font-scale', scale)
  }
  
  /**
   * 设置字体缩放
   */
  const setFontScale = (scale: FontScale) => {
    fontScale.value = scale
  }
  
  /**
   * 获取缩放比例数值
   */
  const getScaleValue = (scale: FontScale): number => {
    const scaleMap = {
      standard: 1.0,
      comfortable: 1.25,
      large: 1.5
    }
    return scaleMap[scale]
  }
  
  // 监听字体缩放变化，保存到本地存储
  watch(fontScale, (newScale) => {
    localStorage.setItem('fontScale', newScale)
    applyFontScale(newScale)
  })
  
  // 组件挂载时加载字体缩放设置
  onMounted(() => {
    loadFontScale()
  })
  
  return {
    fontScale,
    loadFontScale,
    setFontScale,
    applyFontScale,
    getScaleValue
  }
}
