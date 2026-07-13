/**
 * 热点推送 Composable
 * 
 * 提供热点推送的核心功能：
 * - 获取热点行业
 * - 获取行业股票
 * - 获取综合推荐
 * - 前端计算技术综合得分
 */

import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import * as hotSpotApi from '@/api/hotSpot'
import type { HotIndustry, HotSpotStock } from '@/types/hotSpot'
import { calculateStockScores, sortStocksByScore, filterStocksByScore } from '@/utils/hotSpotScoring'

export function useHotSpot() {
  const industries = ref<HotIndustry[]>([])
  const stocks = ref<HotSpotStock[]>([])
  const loading = ref(false)
  const selectedIndustry = ref<string>('')

  /**
   * 加载热点行业
   */
  const loadHotIndustries = async (days = 7, minNews = 5) => {
    loading.value = true
    try {
      console.log('🔍 [useHotSpot] 开始调用 API...')
      console.log('🔍 [useHotSpot] 参数:', { days, min_news: minNews })
      
      const response = await hotSpotApi.getHotIndustries({ days, min_news: minNews })
      
      console.log('📥 [useHotSpot] API 响应:', response)
      console.log('📥 [useHotSpot] response.data:', response.data)
      console.log('📥 [useHotSpot] response.data?.industries:', response.data?.industries)
      
      // 🔥 修正：API返回格式是 { success, message, data: { industries, total } }
      industries.value = response.data?.industries || []
      
      console.log('✅ [useHotSpot] industries.value 已更新:', industries.value)
      console.log('✅ [useHotSpot] industries.value.length:', industries.value.length)
      
      return response.data?.industries || []
    } catch (error: any) {
      console.error('❌ [useHotSpot] API 调用失败:', error)
      console.error('❌ [useHotSpot] error.response:', error.response)
      console.error('❌ [useHotSpot] error.response?.data:', error.response?.data)
      
      ElMessage.error(error.response?.data?.detail || '获取热点行业失败')
      industries.value = []
      return []
    } finally {
      loading.value = false
    }
  }

  /**
   * 加载行业股票（前端计算得分）
   * 
   * @param industry 行业名称
   * @param minScore 最小得分（前端筛选）
   * @param limit 返回数量（前端限制）
   * @param theoryWeights 用户配置的理论权重
   * @param minMarketCap 最小市值
   * @param maxMarketCap 最大市值
   */
  const loadIndustryStocks = async (
    industry: string,
    minScore = 60,
    limit = 20,
    theoryWeights: Record<string, number>,
    minMarketCap?: number,
    maxMarketCap?: number
  ) => {
    loading.value = true
    selectedIndustry.value = industry
    try {
      const response = await hotSpotApi.getIndustryStocks({
        industry,
        min_composite_score: 0,  // 🔥 后端不筛选，前端筛选
        limit: 9999,  // 🔥 后端不限制，前端限制
        use_custom_config: true,
        min_market_cap: minMarketCap,
        max_market_cap: maxMarketCap
      })
      
      // 获取原始股票数据
      let stocksData = response.data?.stocks || []
      
      // 🔥 前端计算技术综合得分
      stocksData = calculateStockScores(stocksData, theoryWeights)
      
      // 🔥 前端筛选（最小得分）
      stocksData = filterStocksByScore(stocksData, minScore)
      
      // 🔥 前端排序（按得分降序）
      stocksData = sortStocksByScore(stocksData, true)
      
      // 🔥 前端限制数量
      stocksData = stocksData.slice(0, limit)
      
      stocks.value = stocksData
      return stocksData
    } catch (error: any) {
      ElMessage.error(error.response?.data?.detail || '获取行业股票失败')
      stocks.value = []
      return []
    } finally {
      loading.value = false
    }
  }

  /**
   * 加载综合推荐（前端计算得分）
   * 
   * @param limit 返回数量（前端限制）
   * @param minScore 最小得分（前端筛选）
   * @param theoryWeights 用户配置的理论权重
   * @param minMarketCap 最小市值
   * @param maxMarketCap 最大市值
   */
  const loadTopPicks = async (
    limit = 20,
    minScore = 70,
    theoryWeights: Record<string, number>,
    minMarketCap?: number,
    maxMarketCap?: number
  ) => {
    loading.value = true
    try {
      const response = await hotSpotApi.getTopPicks({
        limit: 9999,  // 🔥 后端不限制，前端限制
        min_composite_score: 0,  // 🔥 后端不筛选，前端筛选
        use_custom_config: true,
        min_market_cap: minMarketCap,
        max_market_cap: maxMarketCap
      })
      
      // 获取原始股票数据
      let stocksData = response.data?.stocks || []
      
      // 🔥 前端计算技术综合得分
      stocksData = calculateStockScores(stocksData, theoryWeights)
      
      // 🔥 前端筛选（最小得分）
      stocksData = filterStocksByScore(stocksData, minScore)
      
      // 🔥 前端排序（按得分降序）
      stocksData = sortStocksByScore(stocksData, true)
      
      // 🔥 前端限制数量
      stocksData = stocksData.slice(0, limit)
      
      return stocksData
    } catch (error: any) {
      ElMessage.error(error.response?.data?.detail || '获取综合推荐失败')
      return []
    } finally {
      loading.value = false
    }
  }

  return {
    industries,
    stocks,
    loading,
    selectedIndustry,
    loadHotIndustries,
    loadIndustryStocks,
    loadTopPicks
  }
}
