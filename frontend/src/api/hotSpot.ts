/**
 * 热点推送 API
 */

import { ApiClient } from './request'
import type {
  HotIndustry,
  HotSpotStock,
  HotSpotConfig,
  HotSpotPreset,
  TechnicalTheory,
  NewsAnalysisDetail,
  NewsByIndustryResponse
} from '@/types/hotSpot'

/**
 * 获取技术分析理论列表
 */
export const getTheories = () => {
  return ApiClient.get<{ theories: TechnicalTheory[] }>('/api/hot-spot/theories')
}

/**
 * 获取用户配置
 */
export const getConfig = () => {
  return ApiClient.get<HotSpotConfig>('/api/hot-spot/config')
}

/**
 * 保存用户配置
 */
export const saveConfig = (config: Partial<HotSpotConfig>) => {
  return ApiClient.post<HotSpotConfig>('/api/hot-spot/config', config)
}

/**
 * 获取预设策略
 */
export const getPresets = () => {
  return ApiClient.get<{ presets: HotSpotPreset[] }>('/api/hot-spot/presets')
}

/**
 * 获取热点行业
 */
export const getHotIndustries = (params: { days?: number; min_news?: number }) => {
  return ApiClient.get<{ industries: HotIndustry[]; total: number }>('/api/hot-spot/hot-industries', params)
}

/**
 * 获取行业推荐股票
 */
export const getIndustryStocks = (params: {
  industry: string
  min_composite_score?: number
  limit?: number
  use_custom_config?: boolean
  min_market_cap?: number
  max_market_cap?: number
}) => {
  return ApiClient.get<{
    industry: string
    total_stocks: number
    filtered_stocks: number
    stocks: HotSpotStock[]
  }>('/api/hot-spot/industry-stocks', params)
}

/**
 * 获取综合推荐
 */
export const getTopPicks = (params: {
  limit?: number
  min_composite_score?: number
  use_custom_config?: boolean
  min_market_cap?: number
  max_market_cap?: number
}) => {
  return ApiClient.get<{ stocks: HotSpotStock[]; config_snapshot: any }>('/api/hot-spot/top-picks', params)
}

/**
 * 获取新闻分析详情
 */
export const getNewsAnalysisDetail = (analysisId: string) => {
  return ApiClient.get<NewsAnalysisDetail>(`/api/hot-spot/news-analysis/${analysisId}`)
}

/**
 * 按行业筛选新闻
 */
export const getNewsByIndustry = (analysisId: string, industry: string) => {
  return ApiClient.get<NewsByIndustryResponse>(`/api/hot-spot/news-analysis/${analysisId}/by-industry`, {
    industry
  })
}
