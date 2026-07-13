/**
 * 舆情监控类型定义
 */

/**
 * 关联的标准行业
 */
export interface RelatedStandardIndustry {
  industry: string // 标准行业名称
  confidence: number // 置信度 (0-1)
  reasoning: string // 关联原因
}

/**
 * 行业影响
 */
export interface IndustryImpact {
  industry: string // AI识别的行业名称
  impact_score: number // 影响评分
  sentiment: 'positive' | 'negative' | 'neutral' // 情绪
  event_count: number // 相关事件数
  key_drivers: string[] // 关键驱动因素
  related_standard_industries: RelatedStandardIndustry[] // 关联的标准行业
}

/**
 * 技术分析指标
 */
export interface TechnicalIndicators {
  macd?: {
    dif?: number
    dea?: number
    macd?: number
  }
  rsi?: number
  kdj?: {
    k?: number
    d?: number
    j?: number
  }
}

/**
 * 技术分析
 */
export interface TechnicalAnalysis {
  description: string // 技术分析描述
  score: number // 技术评分 (0-100)
  data_date?: string | null // 🔥 数据日期（YYYY-MM-DD）
  indicators: TechnicalIndicators // 技术指标
}

/**
 * 行业股票
 */
export interface IndustryStock {
  code: string // 股票代码
  name: string // 股票名称
  ts_code: string // 完整代码
  market_cap: number // 总市值（元）
  market_cap_display: string // 总市值显示（亿）
  circ_market_cap: number // 流通市值（元）
  circ_market_cap_display: string // 流通市值显示（亿）
  market_cap_date?: string | null // 🔥 市值数据日期（YYYY-MM-DD）
  technical_analysis: TechnicalAnalysis // 技术分析
}

/**
 * 行业股票查询结果
 */
export interface IndustryStocksResult {
  industry: string // 行业名称
  total_stocks: number // 总股票数
  page: number // 当前页码
  limit: number // 每页数量
  total_pages: number // 总页数
  data_date?: string | null // 🔥 数据日期（YYYY-MM-DD）
  stocks: IndustryStock[] // 股票列表
}

/**
 * 舆情报告
 */
export interface SentimentReport {
  analysis_id: string
  user_id?: string
  analyzed_at: string
  status: 'processing' | 'completed' | 'failed'
  time_range: string
  model_used: string
  report?: {
    summary: string
    key_events: any[]
    industry_impact: IndustryImpact[]
    market_sentiment: any
    statistics: any
  }
  conversation_history?: any[]
  error?: string
}
