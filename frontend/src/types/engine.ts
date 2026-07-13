/**
 * 智能投研 - 类型定义
 */

/** 数据来源标记 */
export type AnalysisSource = 'cache' | 'realtime' | 'ai_powered'

/** 舆情维度 */
export interface SentimentDimension {
  score: number
  sentiment: string
  event_count: number
  keywords: string[]
  summary: string
  ai_industry: string
  matched_industry: string
  confidence: number
  source: AnalysisSource
  data_date: string | null
}

/** F-Score 单项评分 */
export interface FScoreCriterion {
  name: string
  passed: boolean
  computable: boolean
  value: number | null
  prior_value: number | null
}

/** 基本面维度 */
export interface FundamentalDimension {
  stock_name: string
  industry: string
  market: string
  total_mv: number | null
  circ_mv: number | null
  pe: number | null
  pe_ttm: number | null
  pb: number | null
  current_price: number | null
  change_percent: number | null
  turnover_rate: number | null
  scoring_method: 'piotroski' | 'valuation_percentile' | 'heuristic'
  fscore_total: number | null
  fscore_computable: number | null
  fscore_criteria: FScoreCriterion[]
  fscore_report_period: string | null
  source: AnalysisSource
  data_date: string | null
}

/** 技术面维度 */
export interface TechnicalDimension {
  composite_score: number
  theory_scores: Record<string, number>
  theory_weights: Record<string, number>
  summary: string
  top_signals: Array<{
    theory: string
    type: string
    strength: number
    description: string
    timestamp?: string | null
    position?: number | null
    pattern_points?: Array<{ name: string; index: number; price: number }>
  }>
  key_levels: {
    support: number[]
    resistance: number[]
  }
  source: AnalysisSource
  data_date: string | null
}

/** 综合评分 */
export interface CompositeScore {
  overall: number
  sentiment_score: number
  fundamental_score: number
  technical_score: number
  recommendation: string
  weights: Record<string, number>
}

/** 统一股票画像 */
export interface UnifiedStockProfile {
  stock_code: string
  stock_name: string
  industry: string
  sentiment: SentimentDimension | null
  fundamental: FundamentalDimension | null
  technical: TechnicalDimension | null
  composite: CompositeScore
  scan_time: string
  data_freshness: string
}

/** 股票基础信息（概念搜索返回） */
export interface StockBasicInfo {
  stock_code: string
  stock_name: string
  industry: string
}

export interface IndustryCandidate {
  industry: string
  ai_concept: string
  reason: string
  confidence: number
  source_concepts: string[]
}

export interface SmartSearchResolveResult {
  type: 'stock_code' | 'industry_candidates'
  query: string
  stock_code?: string
  normalized_query?: string
  candidates?: IndustryCandidate[]
  cache_hit?: boolean
}

export interface IndustryStockItem {
  stock_code: string
  stock_name: string
  industry: string
  market?: string
  trade_date?: string | null
  price?: number | null
  change_percent?: number | null
  total_mv?: number | null
  pe?: number | null
  is_favorite?: boolean
}

export interface IndustryStockListResult {
  industry: string
  total: number
  page: number
  page_size: number
  items: IndustryStockItem[]
}

/** 概念搜索响应 */
export interface ConceptSearchResult {
  concept: string
  matched_industries: string[]
  stocks: StockBasicInfo[]
  total: number
}

/** 分析步骤 */
export interface AnalysisStep {
  name: string
  description: string
  status: 'pending' | 'current' | 'completed' | 'failed'
  weight: number
  progress_percentage?: number
}

/** 分析任务 */
export interface AnalysisTask {
  task_id: string
  stock_code: string
  stock_name?: string
  analysis_type: string       // "multi_agent" | "technical"
  status: string              // "queued" | "running" | "completed" | "failed" | "cancelled"
  progress: number            // 0-100
  message?: string
  current_step?: string       // 当前步骤名（如 "市场分析师正在分析"）
  steps?: AnalysisStep[]      // 分步详情
  created_at?: string
  updated_at?: string
  result_data?: any
  [key: string]: any
}

/** 任务列表响应 */
export interface TaskListResponse {
  tasks: AnalysisTask[]
  total: number
}

/** 深度分析结果 */
export interface DeepAnalysisResult {
  task_id: string
  stock_code: string
  stock_name: string
  status: string
  analysis_mode: string
  quick_profile?: UnifiedStockProfile
  created_at: string
}
