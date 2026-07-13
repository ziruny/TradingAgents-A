/**
 * 技术分析辅助函数
 */

/**
 * 获取理论名称
 */
export function getTheoryName(theory: string | number): string {
  const theoryStr = String(theory)
  const names: Record<string, string> = {
    candlestick: '蜡烛图形态',
    pattern: '经典形态',
    volume_price: '量价分析',
    market_structure: '市场结构',
    fibonacci: '斐波那契',
    harmonic: '和谐形态'
  }
  return names[theoryStr] || theoryStr
}

/**
 * 获取关键水平标签
 */
export function getLevelLabel(levelType: string | number): string {
  const levelTypeStr = String(levelType)
  const labels: Record<string, string> = {
    support_levels: '支撑位',
    resistance_levels: '阻力位',
    retracement_levels: '回调位',
    extension_levels: '扩展位',
    rectangle_top: '矩形顶部',
    rectangle_bottom: '矩形底部',
    volume_surge_levels: '放量水平',
    volume_shrink_levels: '缩量水平'
  }
  return labels[levelTypeStr] || levelTypeStr
}

/**
 * 获取信号标签
 */
export function getSignalLabel(type: string): string {
  const labels: Record<string, string> = {
    buy: '买入',
    sell: '卖出',
    bullish: '看涨',
    bearish: '看跌',
    neutral: '中性'
  }
  return labels[type] || type
}

/**
 * 获取信号类型（Element Plus）
 */
export function getSignalType(type: string): 'success' | 'danger' | 'info' {
  if (type === 'buy') return 'success'
  if (type === 'sell') return 'danger'
  return 'info'
}

/**
 * 获取关键水平类型（Element Plus）
 */
export function getLevelType(levelType: string | number): 'success' | 'danger' | 'info' {
  const levelTypeStr = String(levelType)
  if (levelTypeStr.includes('support')) return 'success'
  if (levelTypeStr.includes('resistance')) return 'danger'
  return 'info'
}

/**
 * 获取置信度类型（Element Plus）
 */
export function getConfidenceType(confidence: number): 'success' | 'warning' | 'info' {
  if (confidence >= 0.8) return 'success'
  if (confidence >= 0.6) return 'warning'
  return 'info'
}

/**
 * 获取信号卡片样式类
 */
export function getSignalCardClass(signal: any): string {
  if (signal.strength >= 80) return 'signal-card--high'
  if (signal.strength >= 60) return 'signal-card--medium'
  return 'signal-card--low'
}

/**
 * 获取强度颜色
 */
export function getStrengthColor(strength: number): string {
  if (strength >= 80) return '#67c23a'
  if (strength >= 60) return '#e6a23c'
  return '#909399'
}

/**
 * 获取推荐类型（Element Plus）
 */
export function getRecommendationType(recommendation: string): 'success' | 'danger' | 'info' {
  if (recommendation === '买入') return 'success'
  if (recommendation === '卖出') return 'danger'
  return 'info'
}

/**
 * 获取置信度标签类型（Element Plus）
 */
export function getConfidenceTagType(confidence: string): 'success' | 'warning' | 'info' {
  if (confidence === '高') return 'success'
  if (confidence === '中') return 'warning'
  return 'info'
}

/**
 * 获取评分颜色
 */
export function getScoreColor(score: number): string {
  if (score >= 80) return '#67c23a'
  if (score >= 60) return '#e6a23c'
  return '#f56c6c'
}

/**
 * 计算评分环形进度偏移量
 */
export function getScoreOffset(score: number): number {
  const circumference = 2 * Math.PI * 54  // 2πr, r=54
  const progress = score / 100
  return circumference * (1 - progress)
}

/**
 * 格式化时间戳
 */
export function formatTimestamp(timestamp: string): string {
  try {
    const date = new Date(timestamp)
    return date.toLocaleString('zh-CN')
  } catch {
    return timestamp
  }
}
