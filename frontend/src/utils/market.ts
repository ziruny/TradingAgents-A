// 市场参数规范化：将各类板块/交易所/缩写统一为分析模块支持的 A股/美股/港股
export const normalizeMarketForAnalysis = (market: any): string => {
  const raw = String(market ?? '').trim()
  const upper = raw.toUpperCase()
  const cn = raw
  const isCrypto = ['数字货币', '加密货币', '虚拟货币'].includes(cn) || ['CRYPTO', 'CRYPTOCURRENCY'].includes(upper)
  const isA = [
    'A股', '主板', '创业板', '科创板', '中小板', '沪市', '深市', '上交所', '深交所', '北交所'
  ].includes(cn) || ['CN', 'SH', 'SZ', 'SSE', 'SZSE', 'BSE'].includes(upper)
  const isHK = ['港股', '港交所'].includes(cn) || ['HK', 'HKEX'].includes(upper)
  const isUS = ['美股', '纳斯达克', '纽交所'].includes(cn) || ['US', 'NASDAQ', 'NYSE', 'AMEX'].includes(upper)
  if (isCrypto) return 'crypto'
  if (isA) return 'a_shares'
  if (isHK) return 'hk_stocks'
  if (isUS) return 'us_stocks'
  return 'a_shares'
}

/**
 * 将交易所代码转换为市场类型
 * @param exchangeCode 交易所代码（如 "sz", "sh", "hk", "us"）
 * @returns 市场类型（"A股", "港股", "美股"）
 */
export const exchangeCodeToMarket = (exchangeCode: string): string => {
  const code = String(exchangeCode ?? '').toLowerCase().trim()

  // A股交易所代码
  if (['sz', 'sh', 'bj', 'sse', 'szse', 'bse'].includes(code)) {
    return 'a_shares'
  }

  // 港股交易所代码
  if (['hk', 'hkex'].includes(code)) {
    return 'hk_stocks'
  }

  // 美股交易所代码
  if (['us', 'nasdaq', 'nyse', 'amex'].includes(code)) {
    return 'us_stocks'
  }

  // 默认返回A股
  return 'a_shares'
}

/**
 * 根据股票代码判断市场类型
 * @param stockCode 股票代码
 * @returns 市场类型（"a_shares", "hk_stocks", "us_stocks"）
 */
export const getMarketByStockCode = (stockCode: string): string => {
  const code = String(stockCode ?? '').trim().toUpperCase()

  // 数字货币：常见交易对/交易所前缀
  if (code.includes(':')) {
    // 例如：BINANCE:BTCUSDT
    return 'crypto'
  }
  if (code.includes('-') || /(USDT|USD)$/.test(code)) {
    // 例如：BTC-USD、BTCUSDT
    return 'crypto'
  }

  // 港股：明确带 .HK 后缀
  if (code.endsWith('.HK')) {
    return 'hk_stocks'
  }

  // A股：6位数字
  if (/^\d{6}$/.test(code)) {
    return 'a_shares'
  }

  // 港股：1-5位数字（3位、4位、5位都是港股）
  // 例如：700(腾讯)、1810(小米)、9988(阿里巴巴)
  if (/^\d{1,5}$/.test(code)) {
    return 'hk_stocks'
  }

  // 美股：纯字母（至少1个字母）
  if (/^[A-Z]+$/.test(code)) {
    return 'us_stocks'
  }

  // 默认返回A股
  return 'a_shares'
}

/**
 * 根据股票代码判断市场类型（返回 market_id 标准格式）
 * @param stockCode 股票代码
 * @returns 市场类型（"a_shares", "hk_stocks", "us_stocks", "crypto"）
 */
export const getMarketCodeByStockCode = (stockCode: string): string => {
  // 直接返回 market_id 格式（标准格式）
  return getMarketByStockCode(stockCode)
}

export default {
  normalizeMarketForAnalysis,
  exchangeCodeToMarket,
  getMarketByStockCode,
  getMarketCodeByStockCode
}

