/**
 * 技术指标计算工具
 * 用于计算股票技术分析指标：MA、MACD、RSI、KDJ等
 */

export interface KlineData {
  time: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

/**
 * 计算简单移动平均线 (SMA)
 */
export function calculateSMA(data: number[], period: number): (number | null)[] {
  const result: (number | null)[] = []
  
  for (let i = 0; i < data.length; i++) {
    if (i < period - 1) {
      result.push(null)
    } else {
      const sum = data.slice(i - period + 1, i + 1).reduce((a, b) => a + b, 0)
      result.push(sum / period)
    }
  }
  
  return result
}

/**
 * 计算指数移动平均线 (EMA)
 */
export function calculateEMA(data: number[], period: number): (number | null)[] {
  const result: (number | null)[] = []
  const multiplier = 2 / (period + 1)
  
  // 第一个EMA值使用SMA
  let ema = data.slice(0, period).reduce((a, b) => a + b, 0) / period
  
  for (let i = 0; i < data.length; i++) {
    if (i < period - 1) {
      result.push(null)
    } else if (i === period - 1) {
      result.push(ema)
    } else {
      ema = (data[i] - ema) * multiplier + ema
      result.push(ema)
    }
  }
  
  return result
}

/**
 * 计算MACD指标
 */
export function calculateMACD(closes: number[], fastPeriod = 12, slowPeriod = 26, signalPeriod = 9) {
  const emaFast = calculateEMA(closes, fastPeriod)
  const emaSlow = calculateEMA(closes, slowPeriod)
  
  // DIF = EMA(12) - EMA(26)
  const dif: (number | null)[] = emaFast.map((fast, i) => {
    const slow = emaSlow[i]
    return fast !== null && slow !== null ? fast - slow : null
  })
  
  // DEA = EMA(DIF, 9)
  const difValues = dif.filter(v => v !== null) as number[]
  const deaValues = calculateEMA(difValues, signalPeriod)
  
  // 填充DEA数组以匹配原始数据长度
  const dea: (number | null)[] = []
  let deaIndex = 0
  for (let i = 0; i < dif.length; i++) {
    if (dif[i] === null) {
      dea.push(null)
    } else {
      dea.push(deaValues[deaIndex] || null)
      deaIndex++
    }
  }
  
  // MACD柱 = (DIF - DEA) * 2
  const macd: (number | null)[] = dif.map((d, i) => {
    const de = dea[i]
    return d !== null && de !== null ? (d - de) * 2 : null
  })
  
  return { dif, dea, macd }
}

/**
 * 计算RSI指标
 */
export function calculateRSI(closes: number[], period = 14): (number | null)[] {
  const result: (number | null)[] = []
  
  for (let i = 0; i < closes.length; i++) {
    if (i < period) {
      result.push(null)
      continue
    }
    
    let gains = 0
    let losses = 0
    
    for (let j = i - period + 1; j <= i; j++) {
      const change = closes[j] - closes[j - 1]
      if (change > 0) {
        gains += change
      } else {
        losses += Math.abs(change)
      }
    }
    
    const avgGain = gains / period
    const avgLoss = losses / period
    
    if (avgLoss === 0) {
      result.push(100)
    } else {
      const rs = avgGain / avgLoss
      const rsi = 100 - (100 / (1 + rs))
      result.push(rsi)
    }
  }
  
  return result
}

/**
 * 计算KDJ指标
 */
export function calculateKDJ(klineData: KlineData[], period = 9, m1 = 3, m2 = 3) {
  const k: (number | null)[] = []
  const d: (number | null)[] = []
  const j: (number | null)[] = []
  
  let prevK = 50
  let prevD = 50
  
  for (let i = 0; i < klineData.length; i++) {
    if (i < period - 1) {
      k.push(null)
      d.push(null)
      j.push(null)
      continue
    }
    
    // 计算周期内的最高价和最低价
    const periodData = klineData.slice(i - period + 1, i + 1)
    const highest = Math.max(...periodData.map(d => d.high))
    const lowest = Math.min(...periodData.map(d => d.low))
    const close = klineData[i].close
    
    // RSV = (收盘价 - 最低价) / (最高价 - 最低价) * 100
    const rsv = highest === lowest ? 0 : ((close - lowest) / (highest - lowest)) * 100
    
    // K = (2/3) * 前一日K + (1/3) * RSV
    const currentK = (2 / m1) * prevK + (1 / m1) * rsv
    
    // D = (2/3) * 前一日D + (1/3) * K
    const currentD = (2 / m2) * prevD + (1 / m2) * currentK
    
    // J = 3K - 2D
    const currentJ = 3 * currentK - 2 * currentD
    
    k.push(currentK)
    d.push(currentD)
    j.push(currentJ)
    
    prevK = currentK
    prevD = currentD
  }
  
  return { k, d, j }
}

/**
 * 计算多条均线
 */
export function calculateMultipleMA(closes: number[], periods: number[] = [5, 10, 20, 30, 60]) {
  const result: { [key: string]: (number | null)[] } = {}
  
  periods.forEach(period => {
    result[`MA${period}`] = calculateSMA(closes, period)
  })
  
  return result
}
