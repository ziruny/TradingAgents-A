/**
 * 技术分析器管理 Composable
 */
import { ref } from 'vue'
import { ApiClient } from '@/api/request'
import type { Analyzer } from '@/types/technicalAnalysis'

export function useTechnicalAnalyzers() {
  const selectedAnalyzers = ref<string[]>([])
  const availableAnalyzers = ref<Analyzer[]>([])
  
  // 加载可用的分析器
  const loadAvailableAnalyzers = async () => {
    try {
      const response = await ApiClient.get('/api/analysis/technical-analysis/theories')
      availableAnalyzers.value = response.data.theories || []
      
      // 默认选中所有启用的分析器
      selectedAnalyzers.value = availableAnalyzers.value
        .filter(a => a.enabled)
        .map(a => a.id)
    } catch (error) {
      console.error('加载分析器失败:', error)
      availableAnalyzers.value = []
    }
  }
  
  // 切换分析器选中状态
  const toggleAnalyzer = (analyzerId: string) => {
    const index = selectedAnalyzers.value.indexOf(analyzerId)
    if (index > -1) {
      selectedAnalyzers.value.splice(index, 1)
    } else {
      selectedAnalyzers.value.push(analyzerId)
    }
    
    // 关联量价指标显示
    if (analyzerId === 'volume_price') {
      const enabled = selectedAnalyzers.value.includes('volume_price')
      const event = new CustomEvent('volume-price-toggle', {
        detail: { enabled }
      })
      window.dispatchEvent(event)
    }
  }
  
  // 全选分析器
  const selectAllAnalyzers = () => {
    selectedAnalyzers.value = availableAnalyzers.value.map(a => a.id)
  }
  
  // 清空选择
  const clearAnalyzers = () => {
    selectedAnalyzers.value = []
  }
  
  return {
    selectedAnalyzers,
    availableAnalyzers,
    loadAvailableAnalyzers,
    toggleAnalyzer,
    selectAllAnalyzers,
    clearAnalyzers
  }
}
