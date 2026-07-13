/**
 * 图表配置管理 Composable
 */
import { ref } from 'vue'

export function useChartConfig() {
  const chartRef = ref<any>()
  const volumePriceEnabled = ref(false)
  
  // 打开图表全屏
  const openChartFullscreen = () => {
    if (chartRef.value) {
      chartRef.value.openFullscreen()
    }
  }
  
  // 切换量价指标显示
  const toggleVolumePriceIndicator = (enabled: boolean) => {
    volumePriceEnabled.value = enabled
    const event = new CustomEvent('volume-price-toggle', {
      detail: { enabled }
    })
    window.dispatchEvent(event)
  }
  
  return {
    chartRef,
    volumePriceEnabled,
    openChartFullscreen,
    toggleVolumePriceIndicator
  }
}
