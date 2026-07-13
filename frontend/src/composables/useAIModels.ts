/**
 * AI模型管理 Composable
 */
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { configApi } from '@/api/config'

export function useAIModels() {
  const availableModels = ref<any[]>([])
  
  // 加载可用的AI模型列表
  const loadAvailableModels = async () => {
    try {
      const llmConfigs = await configApi.getLLMConfigs()
      
      // 过滤：只显示启用的模型
      availableModels.value = llmConfigs
        .filter((config: any) => config.enabled)
        .map((config: any) => ({
          value: config.model_spec || config.model_name,
          label: config.display_name || config.model_name,
          provider: config.provider,
          model_name: config.model_name,
          supports_tool_calling: config.supports_tool_calling
        }))
      
      console.log('✅ 加载了', availableModels.value.length, '个可用模型')
    } catch (error: any) {
      console.error('加载模型列表失败:', error)
      
      if (error.response?.status === 403) {
        ElMessage.warning('您没有权限查看模型配置')
      } else {
        ElMessage.error('加载模型列表失败')
      }
      
      availableModels.value = []
    }
  }
  
  return {
    availableModels,
    loadAvailableModels
  }
}
