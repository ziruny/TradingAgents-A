/**
 * 技术分析相关类型定义
 */

/**
 * 分析器配置
 */
export interface AnalyzerConfig {
  volume_price: {
    volume_ma_period: number
  }
}

/**
 * 分析器信息
 */
export interface Analyzer {
  id: string
  name: string
  description: string
  enabled: boolean
}

/**
 * 技术分析信号
 */
export interface TechnicalSignal {
  type: 'buy' | 'sell' | 'neutral'
  strength: number
  description: string
  position: number
  timestamp: string
  pattern_points?: Array<{
    name: string
    index: number
    price: number
  }>
}

/**
 * 关键水平
 */
export interface KeyLevel {
  value: number
  theory_type: string
}

/**
 * 技术分析结果
 */
export interface TechnicalResult {
  theory_type: string
  signals: TechnicalSignal[]
  summary: string
  key_levels: Record<string, number[]>
  metadata: Record<string, any>
  confidence: number
}

/**
 * 分析表单
 */
export interface AnalysisForm {
  stockCode: string
  aiModel: string
  minStrength: number
}

/**
 * 量价指标
 */
export interface VolumeIndicators {
  obv?: number[]
  obv_ma?: number[]
  ad?: number[]
  ad_ma?: number[]
  mfi?: number[]
  adosc?: number[]
  cmf?: number[]
  volume_surge_levels?: number[]
  volume_shrink_levels?: number[]
}

/**
 * 综合分析报告
 */
export interface ComprehensiveReport {
  recommendation: string
  confidence: string
  score: number
  key_points: string[]
  risk_warning: string
}
