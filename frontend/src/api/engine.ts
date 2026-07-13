/**
 * 智能投研 API
 */

import { ApiClient } from './request'
import type {
  UnifiedStockProfile,
  DeepAnalysisResult,
  ConceptSearchResult,
  TaskListResponse,
  SmartSearchResolveResult,
  IndustryStockListResult,
} from '@/types/engine'

/** 多维画像 - 快速扫描单只股票 */
export const quickScan = (stockCode: string) => {
  return ApiClient.get<UnifiedStockProfile>(`/api/engine/quick-scan/${stockCode}`)
}

/** 概念搜索 */
export const conceptToStocks = (params: {
  concept: string
  max_results?: number
}) => {
  return ApiClient.post<ConceptSearchResult>('/api/engine/concept-to-stocks', params)
}

/** 智能搜索解析 */
export const resolveResearchSearch = (params: {
  query: string
  max_candidates?: number
}) => {
  return ApiClient.post<SmartSearchResolveResult>('/api/engine/research-search/resolve', params)
}

/** 行业股票列表 */
export const getResearchIndustryStocks = (params: {
  industry: string
  page?: number
  page_size?: number
}) => {
  return ApiClient.get<IndustryStockListResult>('/api/engine/research-search/industry-stocks', params)
}

/** 多智能体深度分析（异步） */
export const submitDeepAnalysis = (params: {
  stock_code: string
  parameters?: {
    model?: string
    research_depth?: string
    selected_analysts?: string[]
    [key: string]: any
  }
}) => {
  return ApiClient.post<DeepAnalysisResult>('/api/engine/deep-analysis', params)
}

/** 高级技术分析（异步） */
export const submitTechnicalAnalysis = (params: {
  stock_code: string
  parameters?: Record<string, any>
}) => {
  return ApiClient.post<DeepAnalysisResult>('/api/engine/technical-analysis', params)
}

/** 获取用户的任务列表 */
export const getTasks = () => {
  return ApiClient.get<TaskListResponse>('/api/engine/tasks')
}

/** 停止任务 */
export const stopTask = (taskId: string) => {
  return ApiClient.post<{ success: boolean }>(`/api/engine/tasks/${taskId}/stop`)
}

/** 删除任务 */
export const deleteTask = (taskId: string) => {
  return ApiClient.delete<{ success: boolean }>(`/api/engine/tasks/${taskId}`)
}
