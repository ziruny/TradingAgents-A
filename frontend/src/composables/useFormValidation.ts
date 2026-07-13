/**
 * 表单验证 Composable
 */
import { ElMessage } from 'element-plus'

export function useFormValidation() {
  // 验证股票代码
  const validateStockCode = (stockCode: string): boolean => {
    if (!stockCode.trim()) {
      ElMessage.warning('请输入股票代码')
      return false
    }
    return true
  }
  
  // 验证分析器选择
  const validateAnalyzers = (selectedAnalyzers: string[]): boolean => {
    if (selectedAnalyzers.length === 0) {
      ElMessage.warning('请至少选择一个分析理论')
      return false
    }
    return true
  }
  
  // 验证 AI 模型选择
  const validateAIModel = (aiModel: string): boolean => {
    if (!aiModel || !aiModel.trim()) {
      ElMessage.warning('请选择 AI 模型')
      return false
    }
    return true
  }
  
  // 验证表单
  const validateForm = (stockCode: string, selectedAnalyzers: string[], aiModel?: string): boolean => {
    if (!validateStockCode(stockCode)) {
      return false
    }
    
    if (!validateAnalyzers(selectedAnalyzers)) {
      return false
    }
    
    // 如果提供了 aiModel 参数，则验证它
    if (aiModel !== undefined && !validateAIModel(aiModel)) {
      return false
    }
    
    return true
  }
  
  return {
    validateStockCode,
    validateAnalyzers,
    validateAIModel,
    validateForm
  }
}
