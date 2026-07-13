/**
 * 热点推送配置 Composable
 * 
 * 提供配置管理功能：
 * - 加载和保存用户配置
 * - 预设策略管理
 * - 配置验证
 */

import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import * as hotSpotApi from '@/api/hotSpot'
import type { HotSpotConfig, Preset } from '@/types/hotSpot'

export function useHotSpotConfig() {
  const config = ref<HotSpotConfig | null>(null)
  const presets = ref<Preset[]>([])
  const loading = ref(false)
  const saving = ref(false)

  /**
   * 加载配置
   */
  const loadConfig = async () => {
    loading.value = true
    try {
      const response = await hotSpotApi.getConfig()
      // 响应格式：{ success, message, data: HotSpotConfig }
      config.value = response.data || null
      return response.data
    } catch (error: any) {
      ElMessage.error(error.response?.data?.detail || '获取配置失败')
      throw error
    } finally {
      loading.value = false
    }
  }

  /**
   * 保存配置
   */
  const saveConfig = async (newConfig: HotSpotConfig) => {
    // 验证配置
    if (!validateConfig(newConfig)) {
      return false
    }
    
    saving.value = true
    try {
      const response = await hotSpotApi.saveConfig(newConfig)
      // 响应格式：{ success, message, data: HotSpotConfig }
      config.value = response.data || newConfig
      ElMessage.success('配置保存成功')
      return true
    } catch (error: any) {
      ElMessage.error(error.response?.data?.detail || '保存配置失败')
      return false
    } finally {
      saving.value = false
    }
  }

  /**
   * 加载预设策略
   */
  const loadPresets = async () => {
    loading.value = true
    try {
      const response = await hotSpotApi.getPresets()
      presets.value = response.presets || []
      return response.presets || []
    } catch (error: any) {
      ElMessage.error(error.response?.data?.detail || '获取预设策略失败')
      presets.value = []
      return []
    } finally {
      loading.value = false
    }
  }

  /**
   * 应用预设策略
   */
  const applyPreset = (presetId: string) => {
    const preset = presets.value.find(p => p.id === presetId)
    if (!preset) {
      ElMessage.error('预设策略不存在')
      return false
    }
    
    config.value = {
      ...preset.config,
      preset: presetId
    }
    
    ElMessage.success(`已应用预设策略：${preset.name}`)
    return true
  }

  /**
   * 验证配置（静默版本，不显示错误消息）
   */
  const checkConfigValid = (cfg: HotSpotConfig): boolean => {
    // 验证技术理论权重总和（只有当有权重时才验证）
    const theoryWeights = cfg.theory_weights || {}
    if (Object.keys(theoryWeights).length > 0) {
      const theoryWeightsSum = Object.values(theoryWeights).reduce(
        (sum, weight) => sum + weight,
        0
      )
      
      if (theoryWeightsSum !== 100) {
        return false
      }
    }
    
    return true
  }

  /**
   * 验证配置（带错误消息）
   */
  const validateConfig = (cfg: HotSpotConfig): boolean => {
    // 验证技术理论权重总和（只有当有权重时才验证）
    const theoryWeights = cfg.theory_weights || {}
    if (Object.keys(theoryWeights).length > 0) {
      const theoryWeightsSum = Object.values(theoryWeights).reduce(
        (sum, weight) => sum + weight,
        0
      )
      
      if (theoryWeightsSum !== 100) {
        ElMessage.error(`技术理论权重总和必须为100%，当前为${theoryWeightsSum}%`)
        return false
      }
    }
    
    return true
  }

  /**
   * 配置是否有效（静默检查，不显示错误消息）
   */
  const isConfigValid = computed(() => {
    if (!config.value) {
      return false
    }
    return checkConfigValid(config.value)
  })

  /**
   * 更新理论权重
   */
  const updateTheoryWeights = (weights: Record<string, number>) => {
    if (config.value) {
      config.value.theory_weights = weights
    }
  }

  return {
    config,
    presets,
    loading,
    saving,
    isConfigValid,
    loadConfig,
    saveConfig,
    loadPresets,
    applyPreset,
    validateConfig,
    updateTheoryWeights
  }
}
