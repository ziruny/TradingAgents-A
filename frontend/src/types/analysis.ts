// 分析状态枚举
export enum AnalysisStatus {
  PENDING = 'pending',
  PROCESSING = 'processing',
  COMPLETED = 'completed',
  FAILED = 'failed',
  CANCELLED = 'cancelled'
}

// 批次状态枚举
export enum BatchStatus {
  PENDING = 'pending',
  PROCESSING = 'processing',
  COMPLETED = 'completed',
  PARTIAL_SUCCESS = 'partial_success',
  FAILED = 'failed',
  CANCELLED = 'cancelled'
}

// 分析参数
export interface AnalysisParameters {
  market_type: 'A股' | '美股' | '港股'
  analysis_date?: string
  research_depth: '快速' | '基础' | '标准' | '深度' | '全面'
  selected_analysts: string[]
  custom_prompt?: string
  include_charts: boolean
  language: 'zh-CN' | 'en-US'
  model?: string
}

// 分析结果
export interface AnalysisResult {
  analysis_id: string
  summary?: string
  recommendation?: string
  confidence_score?: number
  risk_level?: string
  key_points: string[]
  detailed_analysis?: Record<string, any>
  charts: string[]
  tokens_used: number
  execution_time: number
  error_message?: string
}

// 分析任务
export interface AnalysisTask {
  id: string
  task_id: string
  batch_id?: string
  user_id: string
  symbol?: string  // 主字段：6位股票代码
  stock_code?: string  // 兼容字段（已废弃）
  stock_name?: string
  status: AnalysisStatus
  priority: number
  progress: number
  
  // 时间戳
  created_at: string
  started_at?: string
  completed_at?: string
  
  // 执行信息
  worker_id?: string
  parameters: AnalysisParameters
  result?: AnalysisResult
  
  // 重试机制
  retry_count: number
  max_retries: number
  last_error?: string
}

// 分析批次
export interface AnalysisBatch {
  id: string
  batch_id: string
  user_id: string
  title: string
  description?: string
  status: BatchStatus
  
  // 任务统计
  total_tasks: number
  completed_tasks: number
  failed_tasks: number
  cancelled_tasks: number
  progress: number
  
  // 时间戳
  created_at: string
  started_at?: string
  completed_at?: string
  
  // 配置参数
  parameters: AnalysisParameters
  
  // 结果摘要
  results_summary?: Record<string, any>
}

// 股票信息（统一前后端字段名）
export interface StockInfo {
  // 基础信息
  symbol: string  // 主字段：6位股票代码
  code?: string   // 兼容字段（已废弃）
  full_symbol?: string  // 完整代码（如 000001.SZ）
  name: string
  market: string
  industry?: string
  area?: string
  board?: string         // 板块（主板、创业板、科创板等）
  exchange?: string      // 交易所（上海证券交易所、深圳证券交易所等）

  // 市值信息（亿元）
  total_mv?: number      // 总市值
  circ_mv?: number       // 流通市值

  // 财务指标
  pe?: number            // 市盈率
  pb?: number            // 市净率
  pe_ttm?: number        // 滚动市盈率
  pb_mrq?: number        // 最新市净率
  roe?: number           // 净资产收益率(%)

  // 交易数据
  close?: number         // 收盘价
  pct_chg?: number       // 涨跌幅(%)
  amount?: number        // 成交额
  turnover_rate?: number // 换手率(%)
  volume_ratio?: number  // 量比

  // 技术指标
  ma20?: number          // 20日均线
  rsi14?: number         // RSI指标
  kdj_k?: number         // KDJ-K
  kdj_d?: number         // KDJ-D
  kdj_j?: number         // KDJ-J
  dif?: number           // MACD-DIF
  dea?: number           // MACD-DEA
  macd_hist?: number     // MACD柱状图
}

// 单股分析请求
export interface SingleAnalysisRequest {
  symbol?: string  // 主字段：6位股票代码
  stock_code?: string  // 兼容字段（已废弃）
  parameters?: AnalysisParameters
}

// 批量分析请求
export interface BatchAnalysisRequest {
  title: string
  description?: string
  symbols?: string[]  // 主字段：股票代码列表
  stock_codes?: string[]  // 兼容字段（已废弃）
  parameters?: AnalysisParameters
}

// 分析任务响应
export interface AnalysisTaskResponse {
  task_id: string
  batch_id?: string
  symbol?: string  // 主字段：6位股票代码
  stock_code?: string  // 兼容字段（已废弃）
  stock_name?: string
  status: AnalysisStatus
  progress: number
  created_at: string
  started_at?: string
  completed_at?: string
  result?: AnalysisResult
}

// 分析批次响应
export interface AnalysisBatchResponse {
  batch_id: string
  title: string
  description?: string
  status: BatchStatus
  total_tasks: number
  completed_tasks: number
  failed_tasks: number
  progress: number
  created_at: string
  started_at?: string
  completed_at?: string
  parameters: AnalysisParameters
}

// 分析历史查询参数
export interface AnalysisHistoryQuery {
  status?: AnalysisStatus
  start_date?: string
  end_date?: string
  symbol?: string  // 主字段：股票代码
  stock_code?: string  // 兼容字段（已废弃）
  batch_id?: string
  page: number
  page_size: number
}

// 分析历史响应
export interface AnalysisHistoryResponse {
  tasks: AnalysisTask[]
  batches: AnalysisBatch[]
  total: number
  page: number
  page_size: number
  has_more: boolean
}

// 任务进度信息
export interface TaskProgress {
  task_id: string
  status: AnalysisStatus
  progress: number
  message?: string
  updated_at: string
}

// 批次进度信息
export interface BatchProgress {
  batch_id: string
  status: BatchStatus
  total_tasks: number
  completed_tasks: number
  failed_tasks: number
  progress: number
  updated_at: string
}

// 分析统计信息
export interface AnalysisStats {
  total_analyses: number
  successful_analyses: number
  failed_analyses: number
  success_rate: number
  average_execution_time: number
  total_tokens_used: number
  daily_analyses: number
  monthly_analyses: number
}

// 队列状态信息
export interface QueueStatus {
  pending: number
  processing: number
  completed: number
  failed: number
  queue_size: number
}

// 用户队列状态
export interface UserQueueStatus {
  pending: number
  processing: number
  concurrent_limit: number
  available_slots: number
}

// 分析报告
export interface AnalysisReport {
  id: string
  task_id: string
  batch_id?: string
  title: string
  content: string
  format: 'html' | 'pdf' | 'markdown'
  created_at: string
  download_url?: string
  memory?: MemoryData  // 🔥 新增：历史记忆数据
}

// 🔥 新增：历史记忆数据
export interface MemoryData {
  // 基础信息
  previous_analysis_id: string
  previous_date: string
  time_diff_minutes: number
  
  // 历史判断
  previous_decision: {
    action: string           // 买入/卖出/持有/观望
    confidence: number       // 0-100
    target_price?: number
    stop_loss?: number
    reasoning: string
  }
  
  // 实际表现（用于验证）
  actual_performance: {
    price_change_pct: number      // 股价变化百分比
    market_change_pct?: number    // 大盘变化百分比
    industry_change_pct?: number  // 行业平均变化百分比
    alpha: number                 // 超额收益 = 股价变化 - 行业变化
    days_elapsed: number
  }
  
  // 准确性评估
  accuracy_score: number       // 0-1，基于实际表现计算
  time_weight: number          // 0-1，基于时间衰减
  credibility_score: number    // 0-1，= accuracy_score × time_weight
  
  // 纠偏模式
  correction_mode: boolean     // true = 低可信度，需要纠偏
  correction_reason?: string   // 纠偏原因说明
  
  // 时间周期
  time_horizon: 'short' | 'medium' | 'long'  // 短线/中线/长线
  
  // 仓位建议（假设持仓情况下）
  position_advice?: {
    current_position: string   // 建仓/持有/加仓/减仓/清仓/空仓/未知
    suggested_action: string   // 建仓/持有/加仓/减仓/清仓/观望
    reasoning: string
  }
  
  // 记忆摘要（用于 Prompt）
  summary: string
}
