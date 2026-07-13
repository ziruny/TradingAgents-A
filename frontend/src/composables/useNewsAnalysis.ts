/**
 * 新闻分析 Composable
 * 
 * 提供新闻分析详情的数据加载、筛选、排序功能
 */

import { ref, computed } from 'vue'
import { getNewsAnalysisDetail, getNewsByIndustry } from '@/api/hotSpot'
import type { NewsAnalysisDetail, NewsAnalysis, NewsByIndustryResponse } from '@/types/hotSpot'
import { ElMessage } from 'element-plus'

export function useNewsAnalysis() {
  // 状态
  const loading = ref(false)
  const detail = ref<NewsAnalysisDetail | null>(null)
  const newsList = ref<NewsAnalysis[]>([])
  
  // 筛选条件
  const filters = ref({
    industry: '',      // 行业筛选
    sentiment: '',     // 情绪筛选
    keyword: ''        // 关键词筛选
  })
  
  // 排序条件
  const sortBy = ref<'composite_score' | 'time_score' | 'semantic_score' | 'heat_score'>('composite_score')
  const sortOrder = ref<'asc' | 'desc'>('desc')
  
  /**
   * 加载新闻分析详情
   */
  const loadNewsAnalysis = async (analysisId: string) => {
    loading.value = true
    try {
      const response = await getNewsAnalysisDetail(analysisId)
      
      if (response.success) {
        detail.value = response.data
        newsList.value = response.data.news_analysis || []
      } else {
        ElMessage.warning(response.message || '加载失败')
      }
    } catch (error: any) {
      console.error('加载新闻分析详情失败:', error)
      ElMessage.error(error.message || '加载失败')
    } finally {
      loading.value = false
    }
  }
  
  /**
   * 按行业筛选新闻
   */
  const loadNewsByIndustry = async (analysisId: string, industry: string) => {
    loading.value = true
    try {
      const response = await getNewsByIndustry(analysisId, industry)
      
      if (response.success) {
        newsList.value = response.data.news_list || []
        filters.value.industry = industry
      } else {
        ElMessage.warning(response.message || '加载失败')
      }
    } catch (error: any) {
      console.error('按行业筛选新闻失败:', error)
      ElMessage.error(error.message || '加载失败')
    } finally {
      loading.value = false
    }
  }
  
  /**
   * 筛选后的新闻列表
   */
  const filteredNews = computed(() => {
    let result = [...newsList.value]
    
    // 行业筛选
    if (filters.value.industry) {
      result = result.filter(news => {
        const industry = news.final_conclusion?.industry || ''
        return industry.toLowerCase().includes(filters.value.industry.toLowerCase())
      })
    }
    
    // 情绪筛选
    if (filters.value.sentiment) {
      result = result.filter(news => {
        const sentiment = news.final_conclusion?.sentiment || ''
        return sentiment === filters.value.sentiment
      })
    }
    
    // 关键词筛选
    if (filters.value.keyword) {
      const keyword = filters.value.keyword.toLowerCase()
      result = result.filter(news => {
        return news.title.toLowerCase().includes(keyword)
      })
    }
    
    return result
  })
  
  /**
   * 排序后的新闻列表
   */
  const sortedNews = computed(() => {
    const result = [...filteredNews.value]
    
    result.sort((a, b) => {
      const aValue = a[sortBy.value] || 0
      const bValue = b[sortBy.value] || 0
      
      if (sortOrder.value === 'asc') {
        return aValue - bValue
      } else {
        return bValue - aValue
      }
    })
    
    return result
  })
  
  /**
   * 重置筛选条件
   */
  const resetFilters = () => {
    filters.value = {
      industry: '',
      sentiment: '',
      keyword: ''
    }
  }
  
  /**
   * 设置排序
   */
  const setSort = (field: typeof sortBy.value, order: typeof sortOrder.value = 'desc') => {
    sortBy.value = field
    sortOrder.value = order
  }
  
  /**
   * 统计信息
   */
  const statistics = computed(() => {
    if (!detail.value) return null
    
    return {
      total: detail.value.news_analysis?.length || 0,
      filtered: filteredNews.value.length,
      avgScore: detail.value.statistics?.avg_composite_score || 0,
      ...detail.value.statistics
    }
  })
  
  /**
   * 行业列表（去重）
   */
  const industries = computed(() => {
    const industrySet = new Set<string>()
    
    newsList.value.forEach(news => {
      const industry = news.final_conclusion?.industry
      if (industry) {
        industrySet.add(industry)
      }
    })
    
    return Array.from(industrySet).sort()
  })
  
  /**
   * 情绪列表
   */
  const sentiments = [
    { label: '全部', value: '' },
    { label: '积极', value: 'positive' },
    { label: '中性', value: 'neutral' },
    { label: '消极', value: 'negative' }
  ]
  
  return {
    // 状态
    loading,
    detail,
    newsList,
    
    // 筛选和排序
    filters,
    sortBy,
    sortOrder,
    filteredNews,
    sortedNews,
    
    // 方法
    loadNewsAnalysis,
    loadNewsByIndustry,
    resetFilters,
    setSort,
    
    // 计算属性
    statistics,
    industries,
    sentiments
  }
}
