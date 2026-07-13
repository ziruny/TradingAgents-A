/**
 * K线数据管理 Composable
 */
import { ref } from 'vue'
import { ApiClient } from '@/api/request'
import type { VolumeIndicators } from '@/types/technicalAnalysis'

export function useKlineData() {
  const klineData = ref<any[]>([])
  const volumeData = ref<number[]>([])
  const klineDates = ref<string[]>([])
  const volumeIndicators = ref<VolumeIndicators>({})
  
	// 加载K线数据
  const loadKlineData = async (stockCode: string, adj: 'none' | 'qfq' | 'hfq' = 'qfq') => {
    try {
      const response = await ApiClient.get(`/api/stocks/${stockCode}/kline`, {
        period: 'day',
        limit: 120,
        adj
      })
      
      // 后端返回格式：{ success: true, data: { items: [...] } }
      const items = response.data?.items || []
      
      if (items && items.length > 0) {
        klineData.value = items.map((item: any) => [
          item.open,
          item.close,
          item.low,
          item.high
        ])
        
        // A股K线图的成交量按“手”展示，数据库中 volume 为“股”
        volumeData.value = items.map((item: any) => Number(item.volume || 0) / 100)
        klineDates.value = items.map((item: any) => item.time)
      }
    } catch (error) {
      console.error('加载K线数据失败:', error)
      klineData.value = []
      volumeData.value = []
      klineDates.value = []
    }
  }
  
  // 提取量价指标数据
  const extractVolumeIndicators = (analysisResult: any) => {
    console.log('📊 [提取] 开始提取量价指标数据')
    
    if (!analysisResult?.technical_results?.volume_price) {
      console.warn('⚠️ [提取] 没有找到 volume_price 结果')
      return
    }
    
    const volumePriceResult = analysisResult.technical_results.volume_price
    const metadata = volumePriceResult.metadata || {}
    
    // 提取各项指标
    if (metadata.obv_array && Array.isArray(metadata.obv_array)) {
      volumeIndicators.value.obv = metadata.obv_array
      console.log('✅ [提取] OBV数组长度:', metadata.obv_array.length)
    }
    
    if (metadata.obv_ma_array && Array.isArray(metadata.obv_ma_array)) {
      volumeIndicators.value.obv_ma = metadata.obv_ma_array
      console.log('✅ [提取] OBV_MA数组长度:', metadata.obv_ma_array.length)
    }
    
    if (metadata.ad_array && Array.isArray(metadata.ad_array)) {
      volumeIndicators.value.ad = metadata.ad_array
      console.log('✅ [提取] AD数组长度:', metadata.ad_array.length)
    }
    
    if (metadata.ad_ma_array && Array.isArray(metadata.ad_ma_array)) {
      volumeIndicators.value.ad_ma = metadata.ad_ma_array
      console.log('✅ [提取] AD_MA数组长度:', metadata.ad_ma_array.length)
    }
    
    if (metadata.adosc_array && Array.isArray(metadata.adosc_array)) {
      volumeIndicators.value.adosc = metadata.adosc_array
      console.log('✅ [提取] ADOSC数组长度:', metadata.adosc_array.length)
    }
    
    if (metadata.mfi_array && Array.isArray(metadata.mfi_array)) {
      volumeIndicators.value.mfi = metadata.mfi_array
      console.log('✅ [提取] MFI数组长度:', metadata.mfi_array.length)
    }
    
    if (metadata.cmf_array && Array.isArray(metadata.cmf_array)) {
      volumeIndicators.value.cmf = metadata.cmf_array
      console.log('✅ [提取] CMF数组长度:', metadata.cmf_array.length)
    }
    
    console.log('📊 [提取] 提取的量价指标:', volumeIndicators.value)
  }
  
  return {
    klineData,
    volumeData,
    klineDates,
    volumeIndicators,
    loadKlineData,
    extractVolumeIndicators
  }
}
