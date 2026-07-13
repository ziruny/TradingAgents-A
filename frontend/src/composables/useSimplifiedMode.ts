// 前端 UI 重构 - 简化模式 Composable

import { ref, watch, onMounted } from 'vue'

/**
 * 简化模式 Composable
 * 为中老年用户提供简化的界面，隐藏次要功能，减少动画
 */
export function useSimplifiedMode() {
  const simplified = ref(false)
  
  /**
   * 从本地存储加载简化模式设置
   */
  const loadSimplifiedMode = () => {
    const saved = localStorage.getItem('simplifiedMode')
    simplified.value = saved === 'true'
    applySimplifiedMode(simplified.value)
  }
  
  /**
   * 应用简化模式到 DOM
   */
  const applySimplifiedMode = (enabled: boolean) => {
    const root = document.documentElement
    
    if (enabled) {
      root.classList.add('simplified-mode')
    } else {
      root.classList.remove('simplified-mode')
    }
  }
  
  /**
   * 切换简化模式
   */
  const toggleSimplifiedMode = () => {
    simplified.value = !simplified.value
  }
  
  /**
   * 启用简化模式
   */
  const enableSimplifiedMode = () => {
    simplified.value = true
  }
  
  /**
   * 禁用简化模式
   */
  const disableSimplifiedMode = () => {
    simplified.value = false
  }
  
  // 监听简化模式变化，保存到本地存储
  watch(simplified, (enabled) => {
    localStorage.setItem('simplifiedMode', String(enabled))
    applySimplifiedMode(enabled)
  })
  
  // 组件挂载时加载简化模式设置
  onMounted(() => {
    loadSimplifiedMode()
  })
  
  return {
    simplified,
    loadSimplifiedMode,
    toggleSimplifiedMode,
    enableSimplifiedMode,
    disableSimplifiedMode,
    applySimplifiedMode
  }
}
