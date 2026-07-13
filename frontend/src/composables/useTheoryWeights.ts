/**
 * 技术理论权重 Composable
 * 
 * 提供技术理论权重配置功能：
 * - 动态加载理论列表
 * - 权重调整和验证
 * - 自动调整权重总和为100%
 */

import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import * as hotSpotApi from '@/api/hotSpot'
import type { Theory } from '@/types/hotSpot'

export function useTheoryWeights() {
  const theories = ref<Theory[]>([])
  const weights = ref<Record<string, number>>({})
  const loading = ref(false)

  /**
   * 加载理论列表
   */
  const loadTheories = async () => {
    loading.value = true
    try {
      const response = await hotSpotApi.getTheories()
      theories.value = response.theories || []
      
      // 初始化权重（如果还没有）
      if (Object.keys(weights.value).length === 0) {
        initializeWeights(response.theories || [])
      }
    } catch (error: any) {
      ElMessage.error(error.response?.data?.detail || '获取理论列表失败')
      theories.value = []
    } finally {
      loading.value = false
    }
  }

  /**
   * 初始化权重（使用预定义的默认权重）
   */
  const initializeWeights = (theoryList: Theory[]) => {
    const enabledTheories = theoryList.filter(t => t.enabled)
    const count = enabledTheories.length
    
    if (count === 0) {
      return
    }
    
    // 🔥 预定义的默认权重分配（按理论ID顺序）
    // 假设理论顺序为：candlestick, pattern, volume_price, market_structure, fibonacci, harmonic
    const defaultWeights: Record<string, number> = {
      'candlestick': 20,      
      'pattern': 20,          
      'volume_price': 20,     
      'market_structure': 20, 
      'fibonacci': 10,        
      'harmonic': 10          
    }
    
    const newWeights: Record<string, number> = {}
    
    // 使用预定义权重，如果理论不在预定义列表中，则平均分配剩余权重
    let assignedWeight = 0
    const unassignedTheories: Theory[] = []
    
    enabledTheories.forEach(theory => {
      if (defaultWeights[theory.id] !== undefined) {
        newWeights[theory.id] = defaultWeights[theory.id]
        assignedWeight += defaultWeights[theory.id]
      } else {
        unassignedTheories.push(theory)
      }
    })
    
    // 如果有未分配的理论，平均分配剩余权重
    if (unassignedTheories.length > 0) {
      const remainingWeight = 100 - assignedWeight
      const baseWeight = Math.floor(remainingWeight / unassignedTheories.length)
      const remainder = remainingWeight - baseWeight * unassignedTheories.length
      
      unassignedTheories.forEach((theory, index) => {
        newWeights[theory.id] = baseWeight + (index < remainder ? 1 : 0)
      })
    }
    
    weights.value = newWeights
  }

  /**
   * 更新权重（不自动调整其他权重）
   */
  const updateWeight = (theoryId: string, value: number) => {
    weights.value[theoryId] = Math.max(0, Math.min(100, value))
  }

  /**
   * 自动调整权重（已移除，不再使用）
   * 用户需要手动调整权重，只要总和不等于100%就不能保存
   */
  const autoAdjustWeights = (changedTheoryId: string) => {
    // 不再自动调整，用户手动调整即可
  }

  /**
   * 重置权重（平均分配）
   */
  const resetWeights = () => {
    initializeWeights(theories.value)
  }

  /**
   * 设置权重
   */
  const setWeights = (newWeights: Record<string, number>) => {
    weights.value = { ...newWeights }
  }

  /**
   * 权重总和
   */
  const weightsSum = computed(() => {
    return Object.values(weights.value).reduce((sum, weight) => sum + weight, 0)
  })

  /**
   * 权重是否有效（总和为100%）
   */
  const isWeightsValid = computed(() => {
    return weightsSum.value === 100
  })

  /**
   * 权重验证消息
   */
  const weightsValidationMessage = computed(() => {
    const sum = weightsSum.value
    if (sum === 100) {
      return '权重配置正确'
    } else if (sum < 100) {
      return `权重总和不足100%，还差${100 - sum}%`
    } else {
      return `权重总和超过100%，超出${sum - 100}%`
    }
  })

  return {
    theories,
    weights,
    loading,
    weightsSum,
    isWeightsValid,
    weightsValidationMessage,
    loadTheories,
    updateWeight,
    autoAdjustWeights,
    resetWeights,
    setWeights
  }
}
