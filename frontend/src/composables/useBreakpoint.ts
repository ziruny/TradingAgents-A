// 前端 UI 重构 - 响应式断点 Composable

import { ref, computed, onMounted, onUnmounted } from 'vue'

export type Breakpoint = 'mobile' | 'tablet' | 'desktop' | 'large'

/**
 * 响应式断点 Composable
 * 提供响应式断点检测和状态管理
 */
export function useBreakpoint() {
  const breakpoint = ref<Breakpoint>('desktop')
  const windowWidth = ref(0)
  
  /**
   * 更新断点状态
   */
  const updateBreakpoint = () => {
    const width = window.innerWidth
    windowWidth.value = width
    
    if (width < 768) {
      breakpoint.value = 'mobile'
    } else if (width < 1024) {
      breakpoint.value = 'tablet'
    } else if (width < 1440) {
      breakpoint.value = 'desktop'
    } else {
      breakpoint.value = 'large'
    }
  }
  
  /**
   * 防抖处理
   */
  let resizeTimer: number | null = null
  const handleResize = () => {
    if (resizeTimer) {
      clearTimeout(resizeTimer)
    }
    resizeTimer = window.setTimeout(() => {
      updateBreakpoint()
    }, 100)
  }
  
  // 计算属性：是否为移动端
  const isMobile = computed(() => breakpoint.value === 'mobile')
  
  // 计算属性：是否为平板
  const isTablet = computed(() => breakpoint.value === 'tablet')
  
  // 计算属性：是否为桌面端
  const isDesktop = computed(() => breakpoint.value === 'desktop')
  
  // 计算属性：是否为大屏
  const isLarge = computed(() => breakpoint.value === 'large')
  
  // 计算属性：是否为移动端或平板
  const isMobileOrTablet = computed(() => 
    breakpoint.value === 'mobile' || breakpoint.value === 'tablet'
  )
  
  // 计算属性：是否为桌面端或大屏
  const isDesktopOrLarge = computed(() => 
    breakpoint.value === 'desktop' || breakpoint.value === 'large'
  )
  
  // 组件挂载时初始化
  onMounted(() => {
    updateBreakpoint()
    window.addEventListener('resize', handleResize)
  })
  
  // 组件卸载时清理
  onUnmounted(() => {
    window.removeEventListener('resize', handleResize)
    if (resizeTimer) {
      clearTimeout(resizeTimer)
    }
  })
  
  return {
    breakpoint,
    windowWidth,
    isMobile,
    isTablet,
    isDesktop,
    isLarge,
    isMobileOrTablet,
    isDesktopOrLarge,
    updateBreakpoint
  }
}
