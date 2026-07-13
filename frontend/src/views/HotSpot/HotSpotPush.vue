<template>
  <div class="hot-spot-container">
    <!-- 页面标题 -->
    <div class="header-section">
      <div class="title-area">
        <h1>热点推送</h1>
        <p class="subtitle">全局舆情分析 + 个性化技术筛选</p>
      </div>
    </div>
    
    <!-- 标签页 -->
    <el-tabs v-model="activeTab" @tab-change="handleTabChange">
      <!-- 热点推送 -->
      <el-tab-pane label="热点推送" name="hot-spot">
        <el-card shadow="never" v-loading="loading">
          <div v-if="latestReport" class="analysis-result">
            <!-- 风险提示 - 最上方，水平占满 -->
            <el-alert
              v-if="latestReport.risk_alerts && latestReport.risk_alerts.length > 0"
              type="warning"
              :closable="false"
              class="risk-alert-full"
            >
              <template #title>
                <div class="risk-alert-title">
                  <el-icon class="risk-alert-icon"><WarningFilled /></el-icon>
                  风险提示
                </div>
              </template>
              <ul class="risk-alert-list">
                <li v-for="(alert, index) in latestReport.risk_alerts" :key="index" class="risk-alert-item">
                  <el-tag 
                    :type="getSeverityType(alert.severity)" 
                    class="risk-alert-tag"
                    :class="`risk-severity-${alert.severity}`"
                  >
                    {{ getRiskTypeText(alert.type) }}
                  </el-tag>
                  <span class="risk-alert-text">{{ alert.description }}</span>
                </li>
              </ul>
            </el-alert>
            
            <!-- 市场情绪、关键事件、热点行业 - 水平排列 -->
            <div class="overview-cards-row">
              <!-- 市场情绪 -->
              <el-card shadow="never" class="overview-card-item mobile-card">
                <div class="overview-header">
                  <span class="overview-title">
                    <el-icon style="margin-right: 4px;"><TrendCharts /></el-icon>
                    市场情绪
                  </span>
                </div>
                
                <div class="sentiment-overall">
                  <div class="sentiment-icon" :class="getSentimentIconClass(latestReport.market_sentiment)">
                    <el-icon :size="32">
                      <component :is="getSentimentIcon(latestReport.market_sentiment)" />
                    </el-icon>
                  </div>
                  <div class="sentiment-info">
                    <div class="sentiment-value">{{ getSentimentText(latestReport.market_sentiment) }}</div>
                    <div class="sentiment-desc">{{ latestReport.market_sentiment?.description || '暂无描述' }}</div>
                  </div>
                </div>
              </el-card>
              
              <!-- 关键事件 -->
              <el-card shadow="never" class="overview-card-item mobile-card">
                <div class="overview-header">
                  <span class="overview-title">
                    <el-icon style="margin-right: 4px;"><Document /></el-icon>
                    关键事件
                  </span>
                  <el-tag size="small" type="primary">{{ latestReport.key_events?.length || 0 }}</el-tag>
                </div>
                <div class="stat-display">
                  <div class="stat-number">{{ latestReport.key_events?.length || 0 }}</div>
                  <div class="stat-label">个重要事件</div>
                </div>
              </el-card>
              
              <!-- 热点行业 -->
              <el-card shadow="never" class="overview-card-item mobile-card">
                <div class="overview-header">
                  <span class="overview-title">
                    <el-icon style="margin-right: 4px;"><TrendCharts /></el-icon>
                    热点行业
                  </span>
                  <el-tag size="small" type="success">{{ industries.length }}</el-tag>
                </div>
                <div class="stat-display">
                  <div class="stat-number">{{ industries.length }}</div>
                  <div class="stat-label">个热门行业</div>
                </div>
              </el-card>
            </div>
            
            <!-- 关键事件（独立卡片，全宽）-->
            <el-card shadow="never" class="mobile-card" style="margin-bottom: 16px;">
              <template #header>
                <div class="card-header">
                  <span>关键事件</span>
                  <el-tag size="small">{{ latestReport.key_events?.length || 0 }} 个</el-tag>
                </div>
              </template>
              <div class="compact-list">
                <div 
                  v-for="(event, index) in latestReport.key_events" 
                  :key="index"
                  class="compact-item"
                >
                  <div class="compact-item-header">
                    <span class="compact-item-title">{{ event.title }}</span>
                    <el-tag 
                      :type="event.importance >= 80 ? 'danger' : event.importance >= 60 ? 'warning' : 'info'" 
                      size="small"
                    >
                      {{ event.importance }}
                    </el-tag>
                  </div>
                  <div class="compact-item-meta">
                    <!-- 情绪标签 -->
                    <el-tag 
                      :type="event.sentiment === 'positive' ? 'success' : event.sentiment === 'negative' ? 'danger' : 'info'" 
                      size="small"
                    >
                      {{ getSentimentText(event.sentiment) }}
                    </el-tag>
                    
                    <!-- 🔥 预期交易标签 -->
                    <el-tag
                      v-if="event.expectation_trading && event.expectation_trading.label !== '无预期交易'"
                      :class="getExpectationClass(event.expectation_trading.label)"
                      size="small"
                      class="expectation-tag"
                    >
                      {{ event.expectation_trading.label }}
                    </el-tag>
                    
                    <!-- 🔥 预期交易说明（鼠标悬停显示）-->
                    <el-tooltip
                      v-if="event.expectation_trading && event.expectation_trading.reasoning"
                      :content="event.expectation_trading.reasoning"
                      placement="top"
                      effect="dark"
                    >
                      <el-icon class="expectation-info-icon" :size="14">
                        <InfoFilled />
                      </el-icon>
                    </el-tooltip>
                    
                    <!-- 显示多个来源（最多5个）-->
                    <span class="compact-item-sources">
                      来源参考：
                      <template v-if="event.sources && event.sources.length > 0">
                        <a
                          v-for="(source, idx) in event.sources"
                          :key="idx"
                          :href="source.url"
                          target="_blank"
                          class="source-link"
                        >
                          {{ source.platform_name }}<span v-if="idx < event.sources.length - 1">、</span>
                        </a>
                      </template>
                      <span v-else class="no-source">未知来源</span>
                    </span>
                  </div>
                  <div v-if="event.affected_industries && event.affected_industries.length > 0" class="compact-item-industries">
                    <span class="industries-label">影响行业：</span>
                    <el-tag 
                      v-for="(industry, idx) in event.affected_industries.slice(0, 5)" 
                      :key="idx"
                      size="small"
                      type="info"
                      style="margin-right: 4px;"
                    >
                      {{ industry }}
                    </el-tag>
                  </div>
                </div>
              </div>
            </el-card>
            
            <!-- 热点行业（独立卡片，全宽）-->
            <el-card shadow="never" class="mobile-card">
              <template #header>
                <div class="card-header">
                  <span>热点行业</span>
                  <el-tag size="small">{{ industries.length }} 个</el-tag>
                </div>
              </template>
              <div class="compact-list">
                <div 
                  v-for="(industry, index) in industries" 
                  :key="index"
                  class="compact-item clickable"
                  @click="handleIndustryClick(industry)"
                >
                  <div class="compact-item-header">
                    <span class="compact-item-title">{{ industry.industry }}</span>
                    <el-tag 
                      :type="industry.sentiment === 'positive' ? 'success' : industry.sentiment === 'negative' ? 'danger' : 'info'" 
                      size="small"
                    >
                      {{ getSentimentText(industry.sentiment) }}
                    </el-tag>
                  </div>
                  <div class="compact-item-progress">
                    <el-progress 
                      :percentage="industry.impact_score" 
                      :color="industry.impact_score >= 80 ? '#f56c6c' : industry.impact_score >= 60 ? '#e6a23c' : '#409eff'" 
                      :show-text="true"
                      :stroke-width="6"
                    />
                  </div>
                  <div class="compact-item-meta">
                    <span class="compact-item-info">{{ industry.event_count }} 个事件</span>
                    <span class="compact-item-info">来源: {{ industry.ai_industry }}</span>
                  </div>
                </div>
              </div>
            </el-card>
          </div>
          
          <el-empty v-else description="暂无热点行业数据" />
        </el-card>
      </el-tab-pane>
      
      <!-- 配置中心（合并关键词配置和权重配置）-->
      <el-tab-pane label="配置中心" name="config">
        <HotSpotConfig @config-saved="handleConfigSaved" />
      </el-tab-pane>
    </el-tabs>
    
    <!-- 行业股票对话框 -->
    <el-dialog
      v-model="stocksDialogVisible"
      :title="`${selectedIndustryName} - 推荐股票`"
      width="90%"
      :fullscreen="isMobile"
      @close="handleDialogClose"
    >
      <div class="industry-stocks-container">
        <!-- 行业信息和筛选器（紧凑单行）-->
        <div class="filter-bar-compact">
          <!-- 行业信息 -->
          <div class="industry-info-inline">
            <span class="info-text">
              <strong>{{ selectedIndustryName }}</strong>
            </span>
            <span v-if="selectedIndustryInfo" class="info-text">
              影响: <span class="impact-value" :class="getImpactClass(selectedIndustryInfo.impact_score)">{{ selectedIndustryInfo.impact_score }}</span>
            </span>
            <span v-if="selectedIndustryInfo" class="info-text">
              事件: {{ selectedIndustryInfo.event_count }}
            </span>
            <el-tag
              v-if="selectedIndustryInfo"
              :type="selectedIndustryInfo.sentiment === 'positive' ? 'success' : selectedIndustryInfo.sentiment === 'negative' ? 'danger' : 'info'"
              size="small"
            >
              {{ getSentimentText(selectedIndustryInfo.sentiment) }}
            </el-tag>
          </div>

          <!-- 筛选器组 -->
          <div class="filters-group">
            <!-- 市值筛选器 -->
            <div class="market-cap-filter-inline">
              <span class="filter-label">市值:</span>
              <el-select
                v-model="marketCapRange"
                placeholder="选择市值"
                size="small"
                style="width: 160px;"
                @change="selectMarketCap"
              >
                <el-option label="全部" value="all" />
                <el-option label="大盘股（>1000亿）" value="large" />
                <el-option label="中盘股（100-1000亿）" value="medium" />
                <el-option label="小盘股（<100亿）" value="small" />
              </el-select>
            </div>

            <!-- 技术分析排序 -->
            <div class="sort-filter-inline">
              <span class="filter-label">排序:</span>
              <el-select
                v-model="sortOrder"
                placeholder="选择排序"
                size="small"
                style="width: 140px;"
                @change="handleSortChange"
              >
                <el-option label="默认" value="default" />
                <el-option label="技术得分↓" value="desc" />
                <el-option label="技术得分↑" value="asc" />
              </el-select>
            </div>
          </div>
        </div>

        <!-- 股票列表 -->
        <div v-loading="stocksLoading" class="stocks-list">
          <div v-if="industryStocks.length > 0">
            <div v-for="stock in industryStocks" :key="stock.stock_code" class="stock-card">
              <div class="stock-header">
                <div class="stock-info">
                  <span class="stock-code">{{ stock.stock_code }}</span>
                  <span class="stock-name">{{ stock.stock_name }}</span>
                </div>
                <div class="market-cap-container">
                  <div class="market-cap">
                    <span class="market-cap-label">总市值：</span>
                    <span class="market-cap-value">{{ formatMarketCap(stock.market_cap?.total_mv) }}</span>
                  </div>
                  <div class="market-cap">
                    <span class="market-cap-label">流通市值：</span>
                    <span class="market-cap-value">{{ formatMarketCap(stock.market_cap?.circ_mv) }}</span>
                  </div>
                  <span v-if="stock.market_cap?.data_date" class="market-cap-date">
                    ({{ stock.market_cap.data_date }})
                  </span>
                </div>
              </div>

              <div class="technical-analysis">
                <div class="ta-header">
                  <span class="ta-title">技术分析</span>
                  <span 
                    v-if="stock.technical?.data_date" 
                    class="ta-date"
                    :class="{ 'ta-date-outdated': !isDataDateToday(stock.technical.data_date) }"
                  >
                    数据截至: {{ stock.technical.data_date }}
                  </span>
                </div>
                <div class="ta-description">{{ stock.technical?.summary || '暂无技术分析' }}</div>
                <div class="ta-score">
                  <span class="score-label">技术评分:</span>
                  <el-progress
                    :percentage="Math.round(stock.technical?.score || 0)"
                    :color="getScoreColor(stock.technical?.score || 0)"
                    :stroke-width="isMobile ? 8 : 10"
                  />
                </div>
                
                <!-- 操作按钮 -->
                <div class="stock-actions">
                  <button
                    class="action-btn action-btn--favorite"
                    :disabled="addingFavorites.has(stock.stock_code)"
                    @click="handleAddToFavorites(stock)"
                  >
                    <el-icon v-if="addingFavorites.has(stock.stock_code)" class="is-loading"><Loading /></el-icon>
                    <el-icon v-else><Star /></el-icon>
                    <span>自选</span>
                  </button>
                  <button
                    class="action-btn action-btn--analysis"
                    @click="handleResearchAnalysis(stock)"
                  >
                    <el-icon><TrendCharts /></el-icon>
                    <span>智能投研</span>
                  </button>
                </div>
              </div>
            </div>

            <!-- 分页 -->
            <el-pagination
              v-model:current-page="page"
              :page-size="limit"
              :total="total"
              layout="prev, pager, next, total"
              @current-change="handlePageChange"
              style="margin-top: 20px; text-align: center;"
            />
          </div>

          <el-empty v-else-if="!stocksLoading && selectedIndustryName" description="该行业暂无推荐股票" />
          <el-empty v-else-if="!stocksLoading" description="请选择一个行业查看股票" />
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Star, TrendCharts, DataAnalysis, Loading, Document, Sunny, Cloudy, MostlyCloudy, WarningFilled, InfoFilled } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { useHotSpot } from '@/composables/useHotSpot'
import { useHotSpotConfig } from '@/composables/useHotSpotConfig'
import HotSpotConfig from './components/HotSpotConfig.vue'
import type { HotIndustry, HotSpotStock } from '@/types/hotSpot'

const router = useRouter()

const {
  industries,
  loading,
  loadHotIndustries
} = useHotSpot()

// 获取用户配置（用于技术理论权重）
const { config: hotSpotConfig, loadConfig } = useHotSpotConfig()

const activeTab = ref('hot-spot')
const stocksDialogVisible = ref(false)
const stocksLoading = ref(false)
const selectedIndustryName = ref('')
const selectedIndustryInfo = ref<HotIndustry | null>(null)  // 选中的行业信息
const industryStocks = ref<HotSpotStock[]>([])  // 当前页显示的股票
const allIndustryStocks = ref<HotSpotStock[]>([])  // 完整的股票数据（用于分页和排序）
const page = ref(1)
const limit = ref(20)
const total = ref(0)
const latestReport = ref<any>(null)  // 最新分析报告
const marketCapRange = ref('all')  // 市值筛选范围
const sortOrder = ref('default')  // 排序方式：default（默认）、desc（降序）、asc（升序）

const isMobile = computed(() => window.innerWidth < 768)

/**
 * 初始化
 */
onMounted(async () => {
  await loadData()
})

/**
 * 获取情绪图标
 */
const getSentimentIcon = (sentiment: any) => {
  const sentimentValue = sentiment?.overall_score || 50
  if (sentimentValue >= 60) return Sunny
  if (sentimentValue <= 40) return MostlyCloudy
  return Cloudy
}

/**
 * 获取情绪图标样式类
 */
const getSentimentIconClass = (sentiment: any) => {
  const sentimentValue = sentiment?.overall_score || 50
  if (sentimentValue >= 60) return 'sentiment-positive'
  if (sentimentValue <= 40) return 'sentiment-negative'
  return 'sentiment-neutral'
}

/**
 * 加载数据
 */
const loadData = async () => {
  try {
    console.log('🔍 [HotSpotPush] 开始加载数据...')
    
    // 🔥 先加载用户配置（用于技术理论权重）
    await loadConfig()
    console.log('✅ [HotSpotPush] 用户配置加载完成:', hotSpotConfig.value)
    
    // 加载热点行业
    await loadHotIndustries(7, 5)
    
    // 加载完整报告（包含关键事件）
    await loadLatestReport()
    
    console.log('✅ [HotSpotPush] 数据加载完成')
  } catch (error) {
    console.error('❌ [HotSpotPush] 加载数据失败:', error)
  }
}

/**
 * 加载最新分析报告
 */
const loadLatestReport = async () => {
  try {
    const { ApiClient } = await import('@/api/request')
    const response = await ApiClient.get('/api/hot-spot/latest-report')
    
    if (response.success && response.data?.report) {
      latestReport.value = response.data.report
      console.log('✅ [HotSpotPush] 最新报告加载成功:', latestReport.value)
    }
  } catch (error) {
    console.error('❌ [HotSpotPush] 加载最新报告失败:', error)
  }
}

/**
 * 打开新闻链接
 */
const openNewsUrl = (url: string) => {
  if (url) {
    window.open(url, '_blank')
  } else {
    ElMessage.info('该新闻暂无详情链接')
  }
}

/**
 * 获取情绪文本（统一函数，支持字符串和对象）
 */
const getSentimentText = (sentiment: string | any): string => {
  // 如果是字符串，直接翻译
  if (typeof sentiment === 'string') {
    const map: Record<string, string> = {
      'positive': '积极',
      'negative': '消极',
      'neutral': '中性',
      'optimistic': '乐观',
      'pessimistic': '悲观',
      'mixed': '复杂'
    }
    return map[sentiment] || sentiment
  }
  
  // 如果是对象，提取 sentiment 字段
  if (!sentiment) return '中性'
  
  const sentimentMap: Record<string, string> = {
    'positive': '积极',
    'negative': '消极',
    'neutral': '中性',
    'optimistic': '乐观',
    'pessimistic': '悲观',
    'mixed': '复杂'
  }
  
  return sentimentMap[sentiment.sentiment] || '中性'
}

/**
 * 获取严重程度类型
 */
const getSeverityType = (severity: string) => {
  const map: Record<string, any> = {
    'high': 'danger',
    'medium': 'warning',
    'low': 'info'
  }
  return map[severity] || 'warning'
}

/**
 * 获取风险类型文本（中文）
 */
const getRiskTypeText = (type: string) => {
  const map: Record<string, string> = {
    // 基础风险类型
    'geopolitical': '地缘政治',
    'market_volatility': '市场波动',
    'energy_supply': '能源供应',
    'currency_fluctuation': '汇率波动',
    'financial_stability': '金融稳定',
    'policy': '政策风险',
    'economic': '经济风险',
    'technical': '技术风险',
    'regulatory': '监管风险',
    
    // 🔥 从截图中看到的类型
    'policy_impact': '政策影响',
    'industry_volatility': '行业波动',
    'market_fluctuation': '市场波动',
    
    // 扩展风险类型（可能出现的其他类型）
    'policy_uncertainty': '政策不确定性',
    'supply_chain': '供应链风险',
    'credit': '信用风险',
    'liquidity': '流动性风险',
    'operational': '运营风险',
    'systemic': '系统性风险',
    'trade': '贸易风险',
    'inflation': '通胀风险',
    'interest_rate': '利率风险',
    'exchange_rate': '汇率风险',
    'commodity': '大宗商品风险',
    'environmental': '环境风险',
    'social': '社会风险',
    'governance': '治理风险'
  }
  
  // 如果找不到映射，返回原值（但这不应该发生）
  const result = map[type] || type
  
  // 如果返回的还是英文（没有找到映射），记录警告
  if (result === type && /^[a-zA-Z_]+$/.test(type)) {
    console.warn(`⚠️ 未找到风险类型的中文映射: ${type}，请添加到映射表中`)
  }
  
  return result
}

/**
 * 获取预期交易标签的样式类
 */
const getExpectationClass = (label: string) => {
  const map: Record<string, string> = {
    '预期利好形成': 'expectation-good-building',
    '预期利好落地': 'expectation-good-landing',
    '预期利空形成': 'expectation-bad-building',
    '预期利空落地': 'expectation-bad-landing',
    '无预期交易': 'expectation-none'
  }
  return map[label] || 'expectation-none'
}

/**
 * 点击行业卡片
 */
const handleIndustryClick = async (industry: HotIndustry) => {
  selectedIndustryName.value = industry.industry
  selectedIndustryInfo.value = industry  // 保存行业信息
  stocksDialogVisible.value = true
  page.value = 1
  await loadIndustryStocks()
}

/**
 * 选择市值范围
 */
const selectMarketCap = async (value: string) => {
  marketCapRange.value = value
  page.value = 1
  await loadIndustryStocks()
}

/**
 * 排序变化处理
 */
const handleSortChange = () => {
  // 重新加载数据（会应用新的排序）
  page.value = 1
  loadIndustryStocks()
}

/**
 * 分页变化处理
 */
const handlePageChange = (newPage: number) => {
  page.value = newPage
  
  // 从完整数据中切片显示当前页
  const startIndex = (page.value - 1) * limit.value
  const endIndex = startIndex + limit.value
  industryStocks.value = allIndustryStocks.value.slice(startIndex, endIndex)
  
  console.log('📄 [handlePageChange] 切换到第', page.value, '页')
  console.log('📄 [handlePageChange] 显示股票数量:', industryStocks.value.length)
}

/**
 * 获取影响程度颜色类名
 */
const getImpactClass = (score: number) => {
  if (score >= 80) return 'impact-high'
  if (score >= 60) return 'impact-medium'
  return 'impact-low'
}

/**
 * 加载行业股票
 */
const loadIndustryStocks = async () => {
  if (!selectedIndustryName.value) return
  
  console.log('🔍 [loadIndustryStocks] 开始加载行业股票...')
  console.log('🔍 [loadIndustryStocks] 行业名称:', selectedIndustryName.value)
  console.log('🔍 [loadIndustryStocks] 市值范围:', marketCapRange.value)
  
  stocksLoading.value = true
  try {
    const { getIndustryStocks } = await import('@/api/hotSpot')
    const { calculateStockScores, filterStocksByScore, sortStocksByScore } = await import('@/utils/hotSpotScoring')
    
    // 根据市值范围设置筛选参数
    let minMarketCap: number | undefined
    let maxMarketCap: number | undefined
    
    switch (marketCapRange.value) {
      case 'large':
        minMarketCap = 100000000000  // 1000亿
        break
      case 'medium':
        minMarketCap = 10000000000   // 100亿
        maxMarketCap = 100000000000  // 1000亿
        break
      case 'small':
        maxMarketCap = 10000000000   // 100亿
        break
      default:
        // 'all' - 不设置筛选
        break
    }
    
    const response = await getIndustryStocks({
      industry: selectedIndustryName.value,
      min_composite_score: 0,  // 🔥 后端不筛选，前端筛选
      limit: 9999,  // 🔥 后端不限制，前端限制
      use_custom_config: true,
      min_market_cap: minMarketCap,
      max_market_cap: maxMarketCap
    })
    
    console.log('📥 [loadIndustryStocks] API 响应:', response)
    console.log('📥 [loadIndustryStocks] response.success:', response.success)
    console.log('📥 [loadIndustryStocks] response.data:', response.data)
    
    // 🔥 修复：response 本身就是 ApiResponse，response.data 才是实际数据
    if (response.success && response.data) {
      let stocksData = response.data.stocks || []
      
      // 🔥 前端计算技术综合得分（使用用户配置的权重）
      const theoryWeights = hotSpotConfig.value?.theory_weights || {}
      console.log('🔍 [loadIndustryStocks] 使用的技术理论权重:', theoryWeights)
      console.log('🔍 [loadIndustryStocks] hotSpotConfig.value:', hotSpotConfig.value)
      
      if (Object.keys(theoryWeights).length > 0) {
        console.log('🔍 [loadIndustryStocks] 开始计算技术综合得分...')
        console.log('🔍 [loadIndustryStocks] 计算前第一只股票:', stocksData[0])
        stocksData = calculateStockScores(stocksData, theoryWeights)
        console.log('✅ [loadIndustryStocks] 已计算技术综合得分')
        console.log('🔍 [loadIndustryStocks] 计算后第一只股票:', stocksData[0])
      } else {
        console.warn('⚠️ [loadIndustryStocks] 未配置技术理论权重，使用默认评分')
      }
      
      // 🔥 前端筛选（最小得分 = 0，不过滤）
      stocksData = filterStocksByScore(stocksData, 0)
      
      // 🔥 前端排序（根据用户选择的排序方式）
      if (sortOrder.value === 'desc') {
        stocksData = sortStocksByScore(stocksData, true)  // 降序
      } else if (sortOrder.value === 'asc') {
        stocksData = sortStocksByScore(stocksData, false)  // 升序
      }
      // sortOrder.value === 'default' 时不排序，保持原始顺序
      
      // 🔥 保存完整的股票数据
      allIndustryStocks.value = stocksData
      total.value = stocksData.length
      
      // 🔥 前端分页
      const startIndex = (page.value - 1) * limit.value
      const endIndex = startIndex + limit.value
      industryStocks.value = stocksData.slice(startIndex, endIndex)
      
      console.log('✅ [loadIndustryStocks] 当前页股票数量:', industryStocks.value.length)
      console.log('✅ [loadIndustryStocks] 总股票数:', total.value)
    } else {
      console.warn('⚠️ [loadIndustryStocks] 响应格式不正确或无数据')
      industryStocks.value = []
      allIndustryStocks.value = []
      total.value = 0
    }
  } catch (error: any) {
    console.error('❌ [loadIndustryStocks] 加载失败:', error)
    console.error('❌ [loadIndustryStocks] error.response:', error.response)
    console.error('❌ [loadIndustryStocks] error.response?.data:', error.response?.data)
    
    ElMessage.error(error.response?.data?.detail || '加载行业股票失败')
    industryStocks.value = []
    total.value = 0
  } finally {
    stocksLoading.value = false
  }
}

/**
 * 关闭对话框
 */
const handleDialogClose = () => {
  selectedIndustryName.value = ''
  selectedIndustryInfo.value = null
  industryStocks.value = []
  allIndustryStocks.value = []  // 🔥 清空完整数据
  page.value = 1
  total.value = 0
  sortOrder.value = 'default'  // 重置排序
}

/**
 * 格式化市值
 */
const formatMarketCap = (value: number | undefined) => {
  if (!value || value <= 0) return '-'
  
  // 单位：元
  if (value >= 1e12) {
    return `${(value / 1e12).toFixed(2)} 万亿`
  } else if (value >= 1e8) {
    return `${(value / 1e8).toFixed(2)} 亿`
  } else if (value >= 1e4) {
    return `${(value / 1e4).toFixed(2)} 万`
  } else {
    return `${value.toFixed(2)} 元`
  }
}

/**
 * 获取评分颜色
 */
const getScoreColor = (score: number) => {
  if (score >= 80) return '#67C23A'
  if (score >= 60) return '#E6A23C'
  return '#F56C6C'
}

/**
 * 判断数据日期是否是今天
 */
const isDataDateToday = (dataDate: string): boolean => {
  if (!dataDate) return false
  
  const today = new Date()
  const todayStr = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`
  
  return dataDate === todayStr
}

/**
 * 标签页切换
 */
const handleTabChange = () => {
  // 可以在这里添加标签页切换的逻辑
}

/**
 * 配置保存后
 */
const handleConfigSaved = async () => {
  ElMessage.success('配置已保存，正在刷新数据...')
  await loadData()
  
  // 🔥 如果对话框已打开，重新加载行业股票数据
  if (stocksDialogVisible.value && selectedIndustryName.value) {
    console.log('🔄 [handleConfigSaved] 对话框已打开，重新加载行业股票...')
    page.value = 1  // 重置到第一页
    await loadIndustryStocks()
    ElMessage.success('股票评分已更新')
  }
}

// 添加自选的 loading 状态
const addingFavorites = ref<Set<string>>(new Set())

/**
 * 添加到自选
 */
const handleAddToFavorites = async (stock: HotSpotStock) => {
  // 防止重复点击
  if (addingFavorites.value.has(stock.stock_code)) {
    console.log('⏭️ 正在添加中，跳过重复请求')
    return
  }
  
  addingFavorites.value.add(stock.stock_code)
  
  try {
    // 使用统一的 favoritesApi
    const { favoritesApi } = await import('@/api/favorites')
    await favoritesApi.add({
      stock_code: stock.stock_code,
      stock_name: stock.stock_name,
      market: 'A股'
    })
    ElMessage.success(`已添加 ${stock.stock_name} 到自选`)
  } catch (error: any) {
    console.error('添加自选失败:', error)
    
    if (error.response?.status === 401) {
      ElMessage.error('登录已过期，请刷新页面重新登录')
    } else if (error.response?.status === 403) {
      ElMessage.error('权限不足，无法添加自选股')
    } else if (error.response?.status === 400) {
      ElMessage.info('该股票已在自选列表中')
    } else {
      ElMessage.error(error.response?.data?.detail || '添加自选失败')
    }
  } finally {
    // 移除 loading 状态
    addingFavorites.value.delete(stock.stock_code)
  }
}

/**
/**
 * 智能投研
 */
const handleResearchAnalysis = (stock: HotSpotStock) => {
  router.push({
    path: '/research-assistant',
    query: {
      code: stock.stock_code
    }
  })
}
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';
@import '@/styles/mixins/responsive';

.hot-spot-container {
  padding: 20px;
  background: $clay-bg-light;
  min-height: 100vh;
  
  html.dark & {
    background: $clay-bg-dark;
  }
  
  @include mobile {
    padding: 12px;
  }
}

.header-section {
  margin-bottom: 16px;
  
  @include mobile {
    margin-bottom: 12px;
  }
}

.title-area {
  h1 {
    font-size: 24px;
    font-weight: 600;
    color: $clay-text-primary-light;
    margin: 0 0 4px 0;
    
    html.dark & {
      color: $clay-text-primary-dark;
    }
    
    @include mobile {
      font-size: 20px;
    }
  }
  
  .subtitle {
    font-size: 13px;
    color: $clay-text-secondary-light;
    margin: 0;
    
    html.dark & {
      color: $clay-text-secondary-dark;
    }
    
    @include mobile {
      font-size: 12px;
    }
  }
}

// 雷达图（充满卡片）- 旧样式，保留
.radar-chart-full {
  width: 100%;
  flex: 1;
  min-height: 120px;
  
  @include mobile {
    min-height: 100px;
  }
}

// 统计数字展示
.stat-display {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex: 1;
  gap: 6px;
}

.stat-number {
  font-size: 40px;
  font-weight: 700;
  background: linear-gradient(135deg, #409eff, #67c23a);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  line-height: 1;
  
  @include mobile {
    font-size: 36px;
  }
}

.stat-label {
  font-size: 12px;
  color: $clay-text-secondary-light;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
  
  @include mobile {
    font-size: 11px;
  }
}

// 关键事件和热点行业左右布局
.events-industries-layout {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-bottom: 16px;
  
  @include mobile {
    grid-template-columns: 1fr;
    gap: 12px;
    margin-bottom: 12px;
  }
}

// 紧凑列表样式（网格布局，一行两个）
.compact-list {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  
  @include mobile {
    grid-template-columns: 1fr;
    gap: 10px;
  }
}

.compact-item {
  @include clay-card(12px, $clay-radius-base);
  padding: 12px;
  transition: all 0.3s ease;
  
  &.clickable {
    cursor: pointer;
    
    &:hover {
      transform: translateY(-2px);
      box-shadow: $clay-shadow-raised-lg;
    }
  }
  
  @include mobile {
    padding: 10px;
  }
}

.compact-item-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 8px;
}

.compact-item-title {
  flex: 1;
  font-size: 13px;
  font-weight: 500;
  color: $clay-text-primary-light;
  line-height: 1.4;
  
  html.dark & {
    color: $clay-text-primary-dark;
  }
  
  @include mobile {
    font-size: 12px;
  }
}

.compact-item-progress {
  margin-bottom: 8px;
}

.compact-item-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 12px;
  color: $clay-text-secondary-light;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
  
  @include mobile {
    font-size: 11px;
  }
}

// 🔥 预期交易标签样式
.expectation-tag {
  font-weight: 500;
  border: 1px solid;
}

.expectation-good-building {
  background: rgba(103, 194, 58, 0.15);
  color: #67c23a;
  border-color: rgba(103, 194, 58, 0.3);
  
  html.dark & {
    background: rgba(103, 194, 58, 0.2);
    color: #85ce61;
    border-color: rgba(103, 194, 58, 0.4);
  }
}

.expectation-good-landing {
  background: rgba(230, 162, 60, 0.15);
  color: #e6a23c;
  border-color: rgba(230, 162, 60, 0.3);
  
  html.dark & {
    background: rgba(230, 162, 60, 0.2);
    color: #ebb563;
    border-color: rgba(230, 162, 60, 0.4);
  }
}

.expectation-bad-building {
  background: rgba(245, 108, 108, 0.15);
  color: #f56c6c;
  border-color: rgba(245, 108, 108, 0.3);
  
  html.dark & {
    background: rgba(245, 108, 108, 0.2);
    color: #f78989;
    border-color: rgba(245, 108, 108, 0.4);
  }
}

.expectation-bad-landing {
  background: rgba(64, 158, 255, 0.15);
  color: #409eff;
  border-color: rgba(64, 158, 255, 0.3);
  
  html.dark & {
    background: rgba(64, 158, 255, 0.2);
    color: #66b1ff;
    border-color: rgba(64, 158, 255, 0.4);
  }
}

.expectation-none {
  display: none; // 不显示"无预期交易"标签
}

.expectation-info-icon {
  cursor: help;
  color: $clay-text-tertiary-light;
  transition: color 0.2s;
  
  &:hover {
    color: $clay-primary;
  }
  
  html.dark & {
    color: $clay-text-tertiary-dark;
    
    &:hover {
      color: $clay-primary;
    }
  }
}

.compact-item-industries {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid rgba(0, 0, 0, 0.06);
  
  html.dark & {
    border-top-color: rgba(255, 255, 255, 0.06);
  }
}

.industries-label {
  font-size: 12px;
  color: $clay-text-secondary-light;
  font-weight: 500;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
  
  @include mobile {
    font-size: 11px;
  }
}

.compact-item-sources,
.compact-item-info {
  font-size: 12px;
  color: $clay-text-secondary-light;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
  
  @include mobile {
    font-size: 11px;
  }
  
  .source-link {
    color: $clay-primary;
    text-decoration: none;
    
    &:hover {
      text-decoration: underline;
    }
  }
  
  .no-source {
    color: $clay-text-tertiary-light;
    
    html.dark & {
      color: $clay-text-tertiary-dark;
    }
  }
}

// 风险提示 - 最上方，水平占满（增强版）
.risk-alert-full {
  margin-bottom: 16px;
  border-radius: $clay-radius-lg;
  
  @include mobile {
    margin-bottom: 12px;
  }
  
  // 标题样式增强
  .risk-alert-title {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 16px !important;
    font-weight: 700 !important;
    margin-bottom: 10px !important;
    color: #e6a23c !important;
    
    @include mobile {
      font-size: 15px !important;
    }
  }
  
  .risk-alert-icon {
    font-size: 20px !important;
    
    @include mobile {
      font-size: 18px !important;
    }
  }
  
  // 列表样式增强
  .risk-alert-list {
    margin: 0;
    padding-left: 20px;
    list-style: none;
    
    @include mobile {
      padding-left: 16px;
    }
  }
  
  .risk-alert-item {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    margin-bottom: 10px;
    padding: 6px 0;
    line-height: 1.8;
    
    &:last-child {
      margin-bottom: 0;
    }
    
    @include mobile {
      gap: 8px;
      margin-bottom: 8px;
      padding: 4px 0;
    }
  }
  
  // 标签样式增强
  .risk-alert-tag {
    flex-shrink: 0;
    font-size: 13px !important;
    padding: 5px 12px !important;
    font-weight: 600 !important;
    border-radius: 6px;
    
    @include mobile {
      font-size: 12px !important;
      padding: 4px 10px !important;
    }
  }
  
  // 根据严重程度添加视觉区分
  .risk-severity-high {
    background: linear-gradient(135deg, #f56c6c, #f78989) !important;
    color: white !important;
    border: none !important;
    box-shadow: 0 2px 8px rgba(245, 108, 108, 0.3);
  }
  
  .risk-severity-medium {
    background: linear-gradient(135deg, #e6a23c, #ebb563) !important;
    color: white !important;
    border: none !important;
    box-shadow: 0 2px 8px rgba(230, 162, 60, 0.3);
  }
  
  .risk-severity-low {
    background: linear-gradient(135deg, #409eff, #66b1ff) !important;
    color: white !important;
    border: none !important;
    box-shadow: 0 2px 8px rgba(64, 158, 255, 0.3);
  }
  
  // 文本样式增强
  .risk-alert-text {
    flex: 1;
    font-size: 14px !important;
    line-height: 1.8 !important;
    color: #606266 !important;
    font-weight: 500;
    
    html.dark & {
      color: rgba(255, 255, 255, 0.85) !important;
    }
    
    @include mobile {
      font-size: 13px !important;
      line-height: 1.7 !important;
    }
  }
  
  // Element Plus Alert 组件样式覆盖
  :deep(.el-alert__content) {
    padding: 4px 0;
  }
  
  :deep(.el-alert__icon) {
    font-size: 22px !important;
    
    @include mobile {
      font-size: 20px !important;
    }
  }
}

// 概览卡片行 - 市场情绪、关键事件、热点行业水平排列
.overview-cards-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-bottom: 16px;
  
  @include mobile {
    grid-template-columns: 1fr;
    gap: 12px;
    margin-bottom: 12px;
  }
}

.overview-card-item {
  @include clay-card(14px, $clay-radius-lg);
  
  :deep(.el-card__body) {
    padding: 14px;
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 140px;
    
    @include mobile {
      padding: 12px;
      min-height: 120px;
    }
  }
}

// 整体情绪（市场情绪卡片内）
.sentiment-overall {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px;
  background: rgba(0, 0, 0, 0.02);
  border-radius: $clay-radius-base;
  margin-top: 10px;
  flex: 1;
  
  html.dark & {
    background: rgba(255, 255, 255, 0.03);
  }
  
  .sentiment-icon {
    width: 48px;
    height: 48px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    
    &.sentiment-positive {
      background: linear-gradient(135deg, #67c23a 0%, #85ce61 100%);
      color: white;
    }
    
    &.sentiment-neutral {
      background: linear-gradient(135deg, #909399 0%, #a6a9ad 100%);
      color: white;
    }
    
    &.sentiment-negative {
      background: linear-gradient(135deg, #f56c6c 0%, #f78989 100%);
      color: white;
    }
    
    .el-icon {
      font-size: 24px;
    }
  }
  
  .sentiment-info {
    flex: 1;
    
    .sentiment-value {
      font-size: 18px;
      font-weight: 600;
      color: $clay-text-primary-light;
      margin-bottom: 4px;
      
      html.dark & {
        color: $clay-text-primary-dark;
      }
    }
    
    .sentiment-desc {
      font-size: 12px;
      color: $clay-text-tertiary-light;
      line-height: 1.5;
      
      html.dark & {
        color: $clay-text-tertiary-dark;
      }
    }
  }
}

// 三个卡片等高布局（旧样式，保留以防需要）
.overview-layout {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-bottom: 16px;
  
  @include mobile {
    grid-template-columns: 1fr;
    gap: 12px;
    margin-bottom: 12px;
  }
}

.overview-card {
  @include clay-card(14px, $clay-radius-lg);
  
  :deep(.el-card__body) {
    padding: 14px;
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 160px;
    
    @include mobile {
      padding: 12px;
      min-height: 140px;
    }
  }
}

// 市场情绪卡片（左侧）
.sentiment-card {
  @include clay-card(14px, $clay-radius-lg);
  
  :deep(.el-card__body) {
    padding: 14px;
    
    @include mobile {
      padding: 12px;
    }
  }
}

.sentiment-content-horizontal {
  display: flex;
  align-items: center;
  gap: 20px;
  padding-top: 4px;
  
  @include mobile {
    flex-direction: column;
    gap: 12px;
  }
}

.sentiment-tag-large {
  @include clay-raised('base', $clay-radius-lg);
  padding: 24px 32px;
  font-size: 28px;
  font-weight: 700;
  border-radius: $clay-radius-lg;
  min-width: 120px;
  text-align: center;
  
  &.sentiment-positive {
    background: linear-gradient(135deg, #67c23a, #85ce61);
    color: white;
    box-shadow: 0 4px 12px rgba(103, 194, 58, 0.3);
  }
  
  &.sentiment-negative {
    background: linear-gradient(135deg, #f56c6c, #f78989);
    color: white;
    box-shadow: 0 4px 12px rgba(245, 108, 108, 0.3);
  }
  
  &.sentiment-neutral {
    background: linear-gradient(135deg, #e6a23c, #ebb563);
    color: white;
    box-shadow: 0 4px 12px rgba(230, 162, 60, 0.3);
  }
  
  @include mobile {
    font-size: 24px;
    padding: 20px 28px;
    min-width: 100px;
  }
}

.radar-chart-horizontal {
  flex: 1;
  height: 160px;
  min-width: 0;
  
  @include mobile {
    width: 100%;
    height: 140px;
  }
}

// 统计卡片列（右侧，上下叠加）
.stats-column {
  display: flex;
  flex-direction: column;
  gap: 16px;
  
  @include mobile {
    gap: 12px;
  }
}

.stat-card {
  @include clay-card(12px, $clay-radius-lg);
  display: flex;
  flex-direction: column;
  justify-content: center;
  
  :deep(.el-card__body) {
    padding: 16px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    
    @include mobile {
      padding: 14px;
    }
  }
}

.stat-header {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
}

.stat-icon {
  font-size: 18px;
}

.stat-title {
  font-size: 13px;
  font-weight: 500;
  color: $clay-text-secondary-light;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
}

.stat-value {
  font-size: 36px;
  font-weight: 700;
  background: linear-gradient(135deg, #409eff, #67c23a);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  line-height: 1;
  
  @include mobile {
    font-size: 32px;
  }
}

.overview-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.overview-title {
  font-size: 15px;
  font-weight: 600;
  color: $clay-text-primary-light;
  
  html.dark & {
    color: $clay-text-primary-dark;
  }
  
  @include mobile {
    font-size: 14px;
  }
}

.help-icon {
  font-size: 14px;
  color: $clay-text-secondary-light;
  cursor: help;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
}

// 统计内容
.stat-content {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 4px;
  padding-top: 8px;
}

.stat-number {
  font-size: 32px;
  font-weight: 600;
  color: $clay-primary;
  line-height: 1;
  
  @include mobile {
    font-size: 28px;
  }
}

.stat-unit {
  font-size: 13px;
  color: $clay-text-secondary-light;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
  
  @include mobile {
    font-size: 12px;
  }
}

.radar-chart-wrapper {
  flex: 1;
  min-width: 0;
  
  @include mobile {
    width: 100%;
  }
}

.radar-chart {
  width: 100%;
  height: 200px;
  
  @include mobile {
    height: 250px;
  }
}

// 卡片头部
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 15px;
  font-weight: 600;
  
  @include mobile {
    font-size: 14px;
  }
}

.mobile-card {
  @include mobile {
    :deep(.el-card__header) {
      padding: 12px 16px;
    }
    
    :deep(.el-card__body) {
      padding: 12px 16px;
    }
  }
}

.mobile-table-wrapper {
  @include mobile {
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
    
    .el-table {
      min-width: 800px;
    }
  }
}

// 行业股票对话框样式
.industry-stocks-container {
  padding: 12px;

  @include mobile {
    padding: 8px;
  }
}

// 筛选栏（紧凑版）
.filter-bar-compact {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 16px;
  background: rgba(0, 0, 0, 0.02);
  border-radius: $clay-radius-base;
  margin-bottom: 16px;
  
  html.dark & {
    background: rgba(255, 255, 255, 0.03);
  }
  
  @include mobile {
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
    padding: 10px 12px;
    margin-bottom: 12px;
  }
}

// 筛选器组
.filters-group {
  display: flex;
  align-items: center;
  gap: 12px;
  
  @include mobile {
    width: 100%;
    flex-direction: column;
    gap: 8px;
  }
}

// 行业信息（内联版）
.industry-info-inline {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  flex: 1;
  
  @include mobile {
    gap: 8px;
  }
}

.info-text {
  font-size: 13px;
  color: $clay-text-secondary-light;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
  
  strong {
    color: $clay-text-primary-light;
    font-weight: 600;
    
    html.dark & {
      color: $clay-text-primary-dark;
    }
  }
  
  @include mobile {
    font-size: 12px;
  }
}

.impact-value {
  font-weight: 600;
  
  &.impact-high {
    color: #f56c6c;
  }
  
  &.impact-medium {
    color: #e6a23c;
  }
  
  &.impact-low {
    color: #409eff;
  }
}

// 市值筛选器（内联版）
.market-cap-filter-inline {
  display: flex;
  align-items: center;
  gap: 6px;
  
  @include mobile {
    width: 100%;
    
    :deep(.el-select) {
      flex: 1;
    }
  }
}

// 排序筛选器（内联版）
.sort-filter-inline {
  display: flex;
  align-items: center;
  gap: 6px;
  
  @include mobile {
    width: 100%;
    
    :deep(.el-select) {
      flex: 1;
    }
  }
}

.filter-label {
  font-size: 13px;
  color: $clay-text-secondary-light;
  white-space: nowrap;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
  
  @include mobile {
    font-size: 12px;
  }
}

.stocks-list {
  min-height: 300px;
}

.stock-card {
  border: 1px solid var(--el-border-color);
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 16px;
  background-color: var(--el-bg-color);
  transition: all 0.3s;

  &:hover {
    box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
  }

  @include mobile {
    padding: 12px;
    margin-bottom: 12px;
  }
}

.stock-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;

  @include mobile {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
}

.stock-info {
  display: flex;
  align-items: center;
  gap: 12px;

  @include mobile {
    gap: 8px;
  }
}

.stock-code {
  font-size: 16px;
  font-weight: 600;
  color: var(--el-color-primary);

  @include mobile {
    font-size: 14px;
  }
}

.stock-name {
  font-size: 14px;
  color: var(--el-text-color-regular);

  @include mobile {
    font-size: 13px;
  }
}

.market-cap-container {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;

  @include mobile {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }
}

.market-cap {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 12px;
  background-color: var(--el-fill-color-light);
  border-radius: 4px;

  @include mobile {
    padding: 3px 10px;
  }
}

.market-cap-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  font-weight: 500;

  @include mobile {
    font-size: 11px;
  }
}

.market-cap-value {
  font-size: 14px;
  color: var(--el-color-primary);
  font-weight: 600;

  @include mobile {
    font-size: 13px;
  }
}

.market-cap-date {
  font-size: 11px;
  color: var(--el-text-color-secondary);
  margin-left: 4px;

  @include mobile {
    font-size: 10px;
  }
}

.technical-analysis {
  background-color: var(--el-fill-color-light);
  border-radius: 6px;
  padding: 12px;

  @include mobile {
    padding: 10px;
  }
}

.ta-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;

  @include mobile {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }
}

.ta-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--el-text-color-primary);

  @include mobile {
    font-size: 12px;
  }
}

.ta-date {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  transition: color 0.3s ease;

  @include mobile {
    font-size: 11px;
  }
  
  // 数据不是今天的，用偏红色标注
  &.ta-date-outdated {
    color: #f56c6c;
    font-weight: 500;
  }
}

.ta-description {
  font-size: 13px;
  color: var(--el-text-color-regular);
  line-height: 1.6;
  margin-bottom: 12px;

  @include mobile {
    font-size: 12px;
    margin-bottom: 10px;
  }
}

.ta-score {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;

  @include mobile {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
    margin-bottom: 10px;
  }
}

.score-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--el-text-color-secondary);
  white-space: nowrap;

  @include mobile {
    font-size: 12px;
  }
}

.stock-actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
  flex-wrap: wrap;

  @include mobile {
    gap: 6px;
  }
}

// 操作按钮样式 - 符合粘土拟态设计系统
.action-btn {
  @include clay-button($clay-radius-base);
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 12px;
  font-size: 13px;
  border: none;
  cursor: pointer;
  transition: all 0.3s ease;
  background: $clay-bg-light-card;
  color: $clay-text-primary-light;
  
  html.dark & {
    background: $clay-bg-dark-card;
    color: $clay-text-primary-dark;
  }
  
  .el-icon {
    font-size: 14px;
  }
  
  span {
    font-weight: 500;
  }
  
  &:hover:not(:disabled) {
    transform: translateY(-1px);
    box-shadow: $clay-shadow-raised;
  }
  
  &:active:not(:disabled) {
    transform: translateY(0);
  }
  
  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  
  // 添加自选按钮 - 主色调
  &--favorite {
    color: $clay-primary;
    
    &:hover:not(:disabled) {
      background: rgba(74, 158, 255, 0.1);
      
      html.dark & {
        background: rgba(74, 158, 255, 0.15);
      }
    }
  }
  
  // 单股分析按钮 - 成功色
  &--analysis {
    color: #67c23a;
    
    &:hover:not(:disabled) {
      background: rgba(103, 194, 58, 0.1);
      
      html.dark & {
        background: rgba(103, 194, 58, 0.15);
      }
    }
  }
  
  // 技术分析按钮 - 警告色
  &--technical {
    color: #e6a23c;
    
    &:hover:not(:disabled) {
      background: rgba(230, 162, 60, 0.1);
      
      html.dark & {
        background: rgba(230, 162, 60, 0.15);
      }
    }
  }
  
  @include mobile {
    padding: 5px 10px;
    font-size: 12px;
    
    .el-icon {
      font-size: 13px;
    }
  }
}

:deep(.el-progress) {
  flex: 1;
  
  @include mobile {
    width: 100%;
  }
}
</style>
