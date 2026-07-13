/**
 * 热点推送类型定义
 */

/**
 * 技术分析理论
 */
export interface Theory {
  id: string
  name: string
  description: string
  enabled: boolean
}

/**
 * 技术分析理论（别名，用于 API）
 */
export type TechnicalTheory = Theory

/**
 * 市值筛选配置
 */
export interface MarketCapFilter {
  min: number  // 最小市值（元）
  max: number  // 最大市值（元）
}

/**
 * 热点推送配置
 */
export interface HotSpotConfig {
  theory_weights: Record<string, number>  // 技术理论权重（百分比）
}

/**
 * 预设策略
 */
export interface Preset {
  id: string
  name: string
  description: string
  config: HotSpotConfig
}

/**
 * 预设策略（别名，用于 API）
 */
export type HotSpotPreset = Preset

/**
 * 舆情数据
 */
export interface SentimentData {
  score: number           // 舆情得分（0-100）
  news_count: number      // 新闻数量
  keywords: string[]      // 关键词
  summary: string         // 摘要
}

/**
 * 技术分析数据
 */
export interface TechnicalData {
  score: number                           // 技术综合得分（0-100）
  theory_scores: Record<string, number>   // 各理论得分
  data_date: string                       // 数据截至日期
  summary: string                         // 摘要
  recommendation_level?: string           // 推荐等级（可选）
  indicators?: Record<string, any>        // 技术指标（可选）
}

/**
 * 市值数据
 */
export interface MarketCapData {
  total_mv: number    // 总市值（元）
  circ_mv: number     // 流通市值（元）
  pe?: number         // 市盈率
  pb?: number         // 市净率
  data_date: string   // 数据截至日期
}

/**
 * 综合评分
 */
export interface CompositeScore {
  score: number                    // 综合评分（0-100）
  recommendation_level: string     // 推荐等级
  sentiment_contribution: number   // 舆情贡献
  technical_contribution: number   // 技术贡献
}

/**
 * 推荐股票
 */
export interface HotSpotStock {
  stock_code: string
  stock_name: string
  industry: string
  sentiment: SentimentData
  technical: TechnicalData
  market_cap: MarketCapData
  composite: CompositeScore
}

/**
 * 热点行业
 */
export interface HotIndustry {
  industry: string        // 标准行业名称
  impact_score: number    // 影响分数（0-100）
  event_count: number     // 事件数量
  sentiment: string       // 情绪（positive/negative/neutral）
  confidence: number      // 置信度（0-1）
  ai_industry: string     // 来源的AI行业
  reasoning: string       // 关联原因
  key_drivers?: string[]  // 关键驱动因素（可选）
  related_standard_industries?: Array<{
    industry: string
    confidence: number
    reasoning: string
  }>
}

/**
 * 行业股票响应
 */
export interface IndustryStocksResponse {
  industry: string
  total_stocks: number
  filtered_stocks: number
  stocks: HotSpotStock[]
}

/**
 * 热点行业响应
 */
export interface HotIndustriesResponse {
  industries: HotIndustry[]
  total: number
}

/**
 * 综合推荐响应
 */
export interface TopPicksResponse {
  stocks: HotSpotStock[]
  total: number
}

/**
 * AI 识别的行业
 */
export interface AIIndustry {
  industry: string      // 行业名称
  confidence: number    // 置信度（0-1）
  reasoning: string     // 关联原因
}

/**
 * 分析轮次
 */
export interface AnalysisRound {
  round: number                    // 轮次（1 或 2）
  market_analyst: Record<string, any>    // 市场分析师的分析结果
  sentiment_analyst: Record<string, any> // 情绪分析师的分析结果
}

/**
 * 最终结论
 */
export interface FinalConclusion {
  industry: string      // 行业
  event_type: string    // 事件类型
  risk_level: string    // 风险等级
  sentiment: string     // 情绪
}

/**
 * 新闻分析
 */
export interface NewsAnalysis {
  title: string                    // 新闻标题
  url: string                      // 新闻链接
  platform_name: string            // 平台名称
  published_at: string             // 发布时间
  semantic_score: number           // 语义相关性得分（0-100）
  time_score: number               // 时间权重得分（0-100）
  heat_score: number               // 新闻热度得分（0-100）
  composite_score: number          // 综合得分（0-100）
  analysis_rounds: AnalysisRound[] // 分析轮次（两轮辩论）
  final_conclusion: FinalConclusion // 最终结论
}

/**
 * 配置快照
 */
export interface ConfigSnapshot {
  enable_per_news_analysis: boolean
  user_focus_prompt?: string
  semantic_weight: number
  time_weight: number
  heat_weight: number
  score_threshold: number
  max_news_count: number
  model_key?: string
  keywords?: string[]
}

/**
 * 新闻分析详情
 */
export interface NewsAnalysisDetail {
  analysis_id: string
  analyzed_at: string
  news_analysis: NewsAnalysis[]
  config_snapshot: ConfigSnapshot
  statistics: {
    total_news: number
    filtered_news: number
    analyzed_news_count: number
    avg_composite_score: number
    [key: string]: any
  }
}

/**
 * 按行业筛选新闻响应
 */
export interface NewsByIndustryResponse {
  industry: string
  news_count: number
  news_list: NewsAnalysis[]
}
