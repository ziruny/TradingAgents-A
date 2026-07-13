/**
 * 分析结果管理 Composable
 */
import { ref, computed } from 'vue'

export function useAnalysisResult() {
  const analysisResult = ref<any>(null)
  const expandedTheories = ref<Record<string, boolean>>({})
  
  // 聚合所有信号
  const allSignals = computed(() => {
    if (!analysisResult.value?.technical_results) return []
    
    const signals: any[] = []
    Object.values(analysisResult.value.technical_results).forEach((result: any) => {
      if (result.signals && Array.isArray(result.signals)) {
        signals.push(...result.signals)
      }
    })
    
    return signals
  })
  
  // 聚合所有关键水平
  const allKeyLevels = computed(() => {
    if (!analysisResult.value?.technical_results) return {}
    
    const levels: Record<string, Array<{value: number, theory_type: string, ratio?: number, metadata?: any}>> = {
      support_levels: [],
      resistance_levels: [],
      retracement_levels: [],
      extension_levels: []
    }
    
    Object.entries(analysisResult.value.technical_results).forEach(([theory, result]: [string, any]) => {
      if (result.key_levels) {
        Object.entries(result.key_levels).forEach(([key, value]: [string, any]) => {
          if (Array.isArray(value) && levels[key]) {
            value.forEach((level: number) => {
              levels[key].push({
                value: level,
                theory_type: theory,
                metadata: result.metadata
              })
            })
          }
        })
      }
    })
    
    // 去重并排序
    Object.keys(levels).forEach(key => {
      const uniqueLevels = new Map()
      levels[key].forEach(item => {
        const roundedValue = Math.round(item.value * 100) / 100
        if (!uniqueLevels.has(roundedValue)) {
          uniqueLevels.set(roundedValue, item)
        }
      })
      
      levels[key] = Array.from(uniqueLevels.values())
      
      if (key.includes('support')) {
        levels[key].sort((a, b) => b.value - a.value)
      } else {
        levels[key].sort((a, b) => a.value - b.value)
      }
    })
    
    return levels
  })
  
  // 切换理论展开状态
  const toggleTheoryExpand = (theory: string | number) => {
    const theoryStr = String(theory)
    expandedTheories.value[theoryStr] = !expandedTheories.value[theoryStr]
  }
  
  // 保存分析结果到缓存
  const saveToCache = (stockCode: string) => {
    if (analysisResult.value) {
      const cacheData = {
        stockCode,
        result: analysisResult.value,
        timestamp: Date.now()
      }
      localStorage.setItem('technical_analysis_cache', JSON.stringify(cacheData))
    }
  }
  
  // 从缓存恢复分析结果
  const restoreFromCache = () => {
    try {
      const cached = localStorage.getItem('technical_analysis_cache')
      if (cached) {
        const cacheData = JSON.parse(cached)
        const cacheAge = Date.now() - cacheData.timestamp
        const maxAge = 24 * 60 * 60 * 1000 // 24小时
        
        if (cacheAge < maxAge) {
          analysisResult.value = cacheData.result
          
          // 初始化展开状态
          if (cacheData.result.technical_results) {
            Object.keys(cacheData.result.technical_results).forEach(theory => {
              expandedTheories.value[theory] = true
            })
          }
          
          return cacheData.stockCode
        } else {
          localStorage.removeItem('technical_analysis_cache')
        }
      }
    } catch (error) {
      console.error('恢复缓存失败:', error)
      localStorage.removeItem('technical_analysis_cache')
    }
    
    return null
  }
  
  return {
    analysisResult,
    expandedTheories,
    allSignals,
    allKeyLevels,
    toggleTheoryExpand,
    saveToCache,
    restoreFromCache
  }
}
