/**
 * 热点推送评分工具函数
 * 
 * 提供前端计算技术综合得分的功能
 */

/**
 * 计算技术综合得分
 * 
 * 核心逻辑：只对有效识别的理论进行加权计算
 * - 未识别的理论（不在 theoryScores 中）不参与计算
 * - 对有效理论的权重进行归一化，确保总权重为100%
 * 
 * 公式：技术综合得分 = Σ(理论得分 × 归一化权重)
 * 
 * @param theoryScores 各理论得分（0-100），只包含有效识别的理论
 * @param theoryWeights 各理论权重（百分比），用户配置的完整权重
 * @returns 技术综合得分（0-100）
 */
export function calculateTechnicalScore(
  theoryScores: Record<string, number>,
  theoryWeights: Record<string, number>
): number {
  try {
    // 没有理论评分，返回0
    if (!theoryScores || Object.keys(theoryScores).length === 0) {
      return 0
    }
    
    // 步骤1：筛选出有效理论的权重
    const validWeights: Record<string, number> = {}
    for (const theory of Object.keys(theoryScores)) {
      if (theory in theoryWeights) {
        validWeights[theory] = theoryWeights[theory]
      }
    }
    
    // 没有匹配的理论权重，返回0
    if (Object.keys(validWeights).length === 0) {
      return 0
    }
    
    // 步骤2：计算有效权重总和
    const totalWeight = Object.values(validWeights).reduce((sum, weight) => sum + weight, 0)
    
    // 有效权重总和为0，返回0
    if (totalWeight === 0) {
      return 0
    }
    
    // 步骤3：归一化权重（确保总和为100%）
    const normalizedWeights: Record<string, number> = {}
    for (const [theory, weight] of Object.entries(validWeights)) {
      normalizedWeights[theory] = (weight / totalWeight) * 100
    }
    
    // 步骤4：加权求和
    let totalScore = 0
    for (const theory of Object.keys(theoryScores)) {
      if (theory in normalizedWeights) {
        totalScore += theoryScores[theory] * (normalizedWeights[theory] / 100.0)
      }
    }
    
    // 确保在 0-100 范围内
    const finalScore = Math.max(0, Math.min(100, totalScore))
    
    return Math.round(finalScore * 10) / 10  // 保留1位小数
    
  } catch (error) {
    console.error('计算技术综合得分失败:', error)
    return 0
  }
}

/**
 * 根据技术得分获取推荐等级
 * 
 * @param technicalScore 技术综合得分（0-100）
 * @returns 推荐等级
 */
export function getRecommendationLevel(technicalScore: number): string {
  if (technicalScore >= 90) {
    return '强烈推荐'
  } else if (technicalScore >= 80) {
    return '推荐'
  } else if (technicalScore >= 70) {
    return '关注'
  } else if (technicalScore >= 60) {
    return '观望'
  } else {
    return '不推荐'
  }
}

/**
 * 批量计算股票的技术综合得分
 * 
 * @param stocks 股票列表
 * @param theoryWeights 用户配置的理论权重
 * @returns 计算后的股票列表（原地修改）
 */
export function calculateStockScores(
  stocks: any[],
  theoryWeights: Record<string, number>
): any[] {
  for (const stock of stocks) {
    if (stock.technical && stock.technical.theory_scores) {
      // 计算技术综合得分
      const score = calculateTechnicalScore(
        stock.technical.theory_scores,
        theoryWeights
      )
      
      // 更新得分和推荐等级
      stock.technical.score = score
      stock.technical.recommendation_level = getRecommendationLevel(score)
      
      // 🔥 重新生成 summary 文本
      stock.technical.summary = generateSummary(
        score,
        stock.technical.theory_scores,
        theoryWeights
      )
    }
  }
  
  return stocks
}

/**
 * 生成技术分析摘要文本
 * 
 * @param compositeScore 综合评分
 * @param theoryScores 各理论得分
 * @param theoryWeights 用户配置的理论权重
 * @returns 摘要文本
 */
function generateSummary(
  compositeScore: number,
  theoryScores: Record<string, number>,
  theoryWeights: Record<string, number>
): string {
  const theoryCount = Object.keys(theoryScores).length
  
  // 理论名称映射（中文）
  const theoryNameMap: Record<string, string> = {
    'volume_price': '量价分析',
    'candlestick': '蜡烛图形态',
    'trend': '趋势分析',
    'momentum': '动量指标',
    'volatility': '波动率分析',
    'support_resistance': '支撑阻力',
    'pattern': '形态识别'
  }
  
  // 评分等级描述
  const getScoreDesc = (score: number): string => {
    if (score >= 80) return '表现优秀'
    if (score >= 70) return '表现良好'
    if (score >= 60) return '表现一般'
    if (score >= 50) return '表现较弱'
    return '表现不佳'
  }
  
  // 构建摘要
  const parts: string[] = [
    `综合评分 ${compositeScore.toFixed(1)}分（基于${theoryCount}个理论）`
  ]
  
  // 筛选出有效理论（有权重配置的）
  const validTheories = Object.keys(theoryScores)
    .filter(theory => theory in theoryWeights)
    .sort((a, b) => theoryScores[b] - theoryScores[a])  // 按得分降序
    .slice(0, 3)  // 只显示前3个
  
  // 添加各理论得分描述
  for (const theory of validTheories) {
    const theoryName = theoryNameMap[theory] || theory
    const theoryScore = theoryScores[theory]
    const scoreDesc = getScoreDesc(theoryScore)
    parts.push(`${theoryName}${scoreDesc}(${theoryScore.toFixed(1)}分)`)
  }
  
  return parts.join('，')
}

/**
 * 按技术得分排序股票
 * 
 * @param stocks 股票列表
 * @param descending 是否降序（默认true）
 * @returns 排序后的股票列表
 */
export function sortStocksByScore(
  stocks: any[],
  descending: boolean = true
): any[] {
  return stocks.sort((a, b) => {
    const scoreA = a.technical?.score || 0
    const scoreB = b.technical?.score || 0
    return descending ? scoreB - scoreA : scoreA - scoreB
  })
}

/**
 * 按技术得分筛选股票
 * 
 * @param stocks 股票列表
 * @param minScore 最小得分
 * @returns 筛选后的股票列表
 */
export function filterStocksByScore(
  stocks: any[],
  minScore: number
): any[] {
  return stocks.filter(stock => {
    const score = stock.technical?.score || 0
    return score >= minScore
  })
}
