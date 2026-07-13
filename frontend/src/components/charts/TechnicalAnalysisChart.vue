<template>
  <div class="technical-analysis-chart">
    <!-- 形态过滤器 -->
    <div v-if="showFilters" class="pattern-filters">
      <el-checkbox-group v-model="selectedTheories" @change="updateChart">
        <el-checkbox 
          v-for="theory in availableTheories" 
          :key="theory.id" 
          :label="theory.id"
          class="filter-checkbox"
        >
          {{ theory.name }}
        </el-checkbox>
      </el-checkbox-group>
    </div>
    
    <!-- 🔥 量价指标切换开关 -->
    <div v-if="hasVolumeIndicators && selectedTheories.includes('volume_price')" class="indicator-toggles">
      <div class="toggles-header">
        <el-icon><DataAnalysis /></el-icon>
        <span>量价指标</span>
      </div>
      <div class="toggles-content">
        <el-checkbox v-if="props.volumeIndicators?.obv" v-model="volumeIndicatorToggles.obv" @change="updateChart">
          <el-tooltip content="能量潮指标：累积成交量，判断资金流向" placement="top">
            <span>OBV</span>
          </el-tooltip>
        </el-checkbox>
        <el-checkbox v-if="props.volumeIndicators?.ad" v-model="volumeIndicatorToggles.ad" @change="updateChart">
          <el-tooltip content="累积/派发线：衡量资金流入流出" placement="top">
            <span>AD</span>
          </el-tooltip>
        </el-checkbox>
        <el-checkbox v-if="props.volumeIndicators?.mfi" v-model="volumeIndicatorToggles.mfi" @change="updateChart">
          <el-tooltip content="资金流量指标：结合价格和成交量，>80超买，<0超卖" placement="top">
            <span>MFI</span>
          </el-tooltip>
        </el-checkbox>
        <el-checkbox v-if="props.volumeIndicators?.cmf" v-model="volumeIndicatorToggles.cmf" @change="updateChart">
          <el-tooltip content="蔡金资金流量：>0资金流入，<0资金流出" placement="top">
            <span>CMF</span>
          </el-tooltip>
        </el-checkbox>
      </div>
    </div>
    
    <div ref="chartRef" class="chart-container"></div>
    
    <!-- 🔥 信号详情面板（点击三角形标记时显示）-->
    <transition name="slide-up">
      <div v-if="selectedDateSignals.length > 0" class="signals-panel">
        <div class="signals-panel-header">
          <div class="header-left">
            <el-icon><InfoFilled /></el-icon>
            <span>{{ selectedDate }} 的技术信号 ({{ selectedDateSignals.length }})</span>
          </div>
          <el-button 
            type="danger" 
            size="small" 
            :icon="Close" 
            circle 
            @click="clearSelectedSignals"
          />
        </div>
        <div class="signals-panel-content">
          <div 
            v-for="(signal, index) in selectedDateSignals" 
            :key="index"
            class="signal-item"
            :class="`signal-${signal.type}`"
          >
            <div class="signal-header">
              <div class="signal-type">
                <span class="signal-icon" :class="`icon-${signal.type}`">
                  {{ signal.type === 'buy' ? '▲' : signal.type === 'sell' ? '▼' : '●' }}
                </span>
                <span class="signal-label">
                  {{ signal.type === 'buy' ? '买入信号' : signal.type === 'sell' ? '卖出信号' : '中性信号' }}
                </span>
              </div>
              <el-tag :type="signal.strength >= 80 ? 'danger' : signal.strength >= 60 ? 'warning' : 'info'" size="small">
                强度: {{ signal.strength.toFixed(0) }}%
              </el-tag>
            </div>
            <div class="signal-description">
              {{ signal.description }}
            </div>
            <div v-if="signal.theory_type" class="signal-theory">
              <el-tag size="small" effect="plain">{{ getTheoryName(signal.theory_type) }}</el-tag>
            </div>
          </div>
        </div>
      </div>
    </transition>
    
    <!-- 🔥 放大弹窗（Modal模式，非全屏） -->
    <el-dialog
      v-model="fullscreenVisible"
      title="K线图 - 技术分析"
      :width="isMobile ? '95%' : '90%'"
      :fullscreen="false"
      :close-on-click-modal="true"
      :close-on-press-escape="true"
      :append-to-body="true"
      :lock-scroll="true"
      :destroy-on-close="false"
      class="chart-modal-dialog"
      @opened="handleDialogOpened"
      @closed="handleDialogClosed"
    >
      <!-- 🔥 弹窗内容：形态过滤器 + 量价指标开关 + 图表 -->
      <div class="modal-content">
        <!-- 🔥 形态过滤器（和主图表一样）-->
        <div v-if="showFilters" class="pattern-filters">
          <el-checkbox-group v-model="selectedTheories" @change="updateFullscreenChart">
            <el-checkbox 
              v-for="theory in availableTheories" 
              :key="theory.id" 
              :label="theory.id"
              class="filter-checkbox"
            >
              {{ theory.name }}
            </el-checkbox>
          </el-checkbox-group>
        </div>
        
        <!-- 🔥 量价指标开关（只在勾选量价分析时显示）-->
        <div v-if="hasVolumeIndicators && selectedTheories.includes('volume_price')" class="indicator-toggles modal-toggles">
          <div class="toggles-header">
            <el-icon><DataAnalysis /></el-icon>
            <span>量价指标</span>
          </div>
          <div class="toggles-content">
            <el-checkbox v-if="props.volumeIndicators?.obv" v-model="volumeIndicatorToggles.obv" @change="updateFullscreenChart">
              <el-tooltip content="能量潮指标：累积成交量，判断资金流向" placement="top">
                <span>OBV</span>
              </el-tooltip>
            </el-checkbox>
            <el-checkbox v-if="props.volumeIndicators?.ad" v-model="volumeIndicatorToggles.ad" @change="updateFullscreenChart">
              <el-tooltip content="累积/派发线：衡量资金流入流出" placement="top">
                <span>AD</span>
              </el-tooltip>
            </el-checkbox>
            <el-checkbox v-if="props.volumeIndicators?.mfi" v-model="volumeIndicatorToggles.mfi" @change="updateFullscreenChart">
              <el-tooltip content="资金流量指标：结合价格和成交量，>80超买，<20超卖" placement="top">
                <span>MFI</span>
              </el-tooltip>
            </el-checkbox>
            <el-checkbox v-if="props.volumeIndicators?.cmf" v-model="volumeIndicatorToggles.cmf" @change="updateFullscreenChart">
              <el-tooltip content="蔡金资金流量：>0资金流入，<0资金流出" placement="top">
                <span>CMF</span>
              </el-tooltip>
            </el-checkbox>
          </div>
        </div>
        
        <!-- 🔥 图表容器 -->
        <div ref="fullscreenChartRef" class="modal-chart-container"></div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch, computed, nextTick } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import { useBreakpoint } from '@/composables/useBreakpoint'
import { FullScreen, DataAnalysis, InfoFilled, Close } from '@element-plus/icons-vue'  // 🔥 导入图标

console.log('📊 [图表组件] 开始加载 TechnicalAnalysisChart 组件')

interface Signal {
  type: string
  strength: number
  description: string
  position?: number
  timestamp?: string
  theory_type?: string  // 理论类型
  timeframe?: 'short' | 'medium' | 'long'  // 🔥 新增：时间周期
  pattern_points?: Array<{
    name: string
    index: number
    price: number
  }>
}

interface VolumeIndicators {
  obv?: number[]  // OBV指标数据
  ad?: number[]  // AD指标数据
  mfi?: number[]  // MFI指标数据
  cmf?: number[]  // CMF指标数据
}

interface Props {
  klineData: any[]  // K线数据 [[open, close, low, high], ...]
  dates: string[]   // 日期数组
  volumeData?: number[]  // 成交量数据
  signals?: Signal[]  // 技术分析信号
  keyLevels?: Record<string, Array<{value: number, theory_type: string}>>  // 🔥 关键水平（带理论类型）
  volumeIndicators?: VolumeIndicators  // 🔥 量价指标数据
  height?: string
  showFilters?: boolean  // 🔥 是否显示过滤器
  minStrength?: number  // 🔥 最小信号强度（0-100）
  finalRecommendation?: string  // 🔥 AI综合建议（买入/卖出/持有）
  recommendationConfidence?: string  // 🔥 建议置信度（高/中/低）
}

const props = withDefaults(defineProps<Props>(), {
  height: '500px',
  volumeData: () => [],
  signals: () => [],
  keyLevels: () => ({}),
  volumeIndicators: () => ({}),  // 🔥 默认空对象
  showFilters: false,  // 🔥 默认不显示过滤器
  minStrength: 70  // 🔥 默认最小强度70
})

console.log('📊 [图表组件] Props接收:', {
  klineDataLength: props.klineData?.length,
  datesLength: props.dates?.length,
  signalsLength: props.signals?.length,
  finalRecommendation: props.finalRecommendation,
  recommendationConfidence: props.recommendationConfidence
})

// 🔥 选中日期的信号
const selectedDate = ref<string>('')
const selectedDateSignals = ref<Signal[]>([])

// 🔥 清除选中的信号
const clearSelectedSignals = () => {
  selectedDate.value = ''
  selectedDateSignals.value = []
}

// 🔥 获取理论名称
const getTheoryName = (theoryId: string): string => {
  const theoryNames: Record<string, string> = {
    'candlestick': '蜡烛图形态',
    'pattern': '形态识别',
    'harmonic': '和谐交易',
    'fibonacci': '斐波那契',
    'market_structure': '市场结构',
    'volume_price': '量价分析'
  }
  return theoryNames[theoryId] || theoryId
}

const chartRef = ref<HTMLElement>()
const fullscreenChartRef = ref<HTMLElement>()  // 🔥 全屏图表ref
let chartInstance: echarts.ECharts | null = null
let fullscreenChartInstance: echarts.ECharts | null = null  // 🔥 全屏图表实例

const { isMobile } = useBreakpoint()

// 🔥 全屏状态
const fullscreenVisible = ref(false)

// 🔥 判断是否有量价指标数据
const hasVolumeIndicators = computed(() => {
  console.log('📊 [图表] 检查量价指标数据:', props.volumeIndicators)
  console.log('📊 [图表] OBV存在:', !!props.volumeIndicators?.obv)
  console.log('📊 [图表] AD存在:', !!props.volumeIndicators?.ad)
  console.log('📊 [图表] MFI存在:', !!props.volumeIndicators?.mfi)
  console.log('📊 [图表] CMF存在:', !!props.volumeIndicators?.cmf)
  
  const hasData = props.volumeIndicators && (
    props.volumeIndicators.obv ||
    props.volumeIndicators.ad ||
    props.volumeIndicators.mfi ||
    props.volumeIndicators.cmf
  )
  
  console.log('📊 [图表] hasVolumeIndicators:', hasData)
  return hasData
})

// 🔥 可用的理论类型
const availableTheories = computed(() => {
  const theories = new Set<string>()
  
  // 从信号中提取理论类型
  props.signals.forEach(signal => {
    if (signal.theory_type) {
      theories.add(signal.theory_type)
    }
  })
  
  // 🔥 从关键水平中提取理论类型
  if (props.keyLevels) {
    Object.values(props.keyLevels).forEach((levels: any) => {
      if (Array.isArray(levels)) {
        levels.forEach((level: any) => {
          if (level.theory_type) {
            theories.add(level.theory_type)
          }
        })
      }
    })
  }
  
  const theoryNames: Record<string, string> = {
    'candlestick': '蜡烛图形态',
    'pattern': '形态识别',
    'harmonic': '和谐交易',
    'fibonacci': '斐波那契',
    'market_structure': '市场结构',
    'volume_price': '量价分析'
  }
  
  return Array.from(theories).map(id => ({
    id,
    name: theoryNames[id] || id
  }))
})

// 🔥 选中的理论类型（默认全选）
const selectedTheories = ref<string[]>([])

// 🔥 量价指标显示开关
const volumeIndicatorToggles = ref({
  obv: false,  // 默认不显示
  ad: false,
  mfi: false,
  cmf: false
})

// 🔥 初始化选中的理论
watch(() => availableTheories.value, (theories) => {
  if (theories.length > 0 && selectedTheories.value.length === 0) {
    selectedTheories.value = theories.map(t => t.id)
  }
}, { immediate: true })

// 🔥 过滤后的信号（按理论类型和强度过滤）
const filteredSignals = computed(() => {
  if (!props.showFilters) {
    // 如果不显示过滤器，只按强度过滤
    return props.signals.filter(signal => signal.strength >= props.minStrength)
  }
  
  if (selectedTheories.value.length === 0) {
    // 如果没有选中任何理论，不显示任何信号
    return []
  }
  
  // 按理论类型和强度过滤
  return props.signals.filter(signal => 
    signal.theory_type && 
    selectedTheories.value.includes(signal.theory_type) &&
    signal.strength >= props.minStrength
  )
})

// 🔥 日期格式标准化函数
const normalizeDate = (dateStr: string): string => {
  // 将 "2026/2/6" 或 "2026-2-6" 转换为 "2026-02-06"
  const parts = dateStr.replace(/\//g, '-').split('-')
  if (parts.length === 3) {
    const year = parts[0]
    const month = parts[1].padStart(2, '0')
    const day = parts[2].padStart(2, '0')
    return `${year}-${month}-${day}`
  }
  return dateStr
}

// 获取量价信号标记点（在成交量柱状图上）
const getVolumePriceMarkPoints = () => {
  // 🔥 不显示量价信号的三角形标记（因为已经有AI综合建议了）
  console.log('📊 [图表] 不显示量价信号标记（已有AI综合建议）')
  return []
}

// 获取信号标记点
const getSignalMarkPoints = () => {
  // 🔥 只显示AI综合建议标记（在最后一根K线上）
  if (!props.klineData || props.klineData.length === 0) {
    console.log('📊 [图表] 没有K线数据')
    return []
  }
  
  if (!props.finalRecommendation) {
    console.log('📊 [图表] ⚠️ 没有AI综合建议（不应该发生）')
    return []
  }
  
  console.log('📊 [图表] ✅ 显示AI综合建议标记')
  console.log('📊 [图表] finalRecommendation:', props.finalRecommendation)
  console.log('📊 [图表] recommendationConfidence:', props.recommendationConfidence)
  
  const lastIndex = props.klineData.length - 1
  const lastKline = props.klineData[lastIndex]
  
  // 根据建议类型确定标记位置和样式
  const isBuy = props.finalRecommendation === '买入'
  const isSell = props.finalRecommendation === '卖出'
  const yValue = isBuy ? lastKline[2] : isSell ? lastKline[3] : lastKline[1]  // 买入=最低价，卖出=最高价，持有=收盘价
  
  // 根据置信度确定标记大小
  const confidenceSize = props.recommendationConfidence === '高' ? 24 : 
                        props.recommendationConfidence === '中' ? 20 : 16
  
  const markPoint = {
    name: `AI建议: ${props.finalRecommendation}`,
    coord: [lastIndex, yValue],
    value: props.finalRecommendation,
    symbol: isBuy ? 'triangle' : isSell ? 'triangle' : 'circle',
    symbolSize: isMobile.value ? confidenceSize - 4 : confidenceSize,
    symbolRotate: isSell ? 180 : 0,
    symbolOffset: isBuy ? [0, 10] : isSell ? [0, -10] : [0, 0],
    itemStyle: {
      color: isBuy ? '#26a69a' : isSell ? '#ef5350' : '#409EFF',
      borderColor: '#fff',
      borderWidth: 3,
      shadowBlur: 8,
      shadowColor: isBuy ? 'rgba(38, 166, 154, 0.5)' : isSell ? 'rgba(239, 83, 80, 0.5)' : 'rgba(64, 158, 255, 0.5)'
    },
    label: {
      show: true,
      formatter: props.finalRecommendation,
      position: isBuy ? 'bottom' : isSell ? 'top' : 'right',
      fontSize: isMobile.value ? 12 : 14,
      fontWeight: 'bold',
      color: isBuy ? '#26a69a' : isSell ? '#ef5350' : '#409EFF',
      backgroundColor: 'rgba(255, 255, 255, 0.9)',
      padding: [4, 8],
      borderRadius: 4,
      shadowBlur: 4,
      shadowColor: 'rgba(0, 0, 0, 0.2)'
    }
  }
  
  console.log('📊 [图表] 生成的AI综合建议标记:', markPoint)
  return [markPoint]
}

// 获取形态连线
const getPatternLines = () => {
  if (!filteredSignals.value || filteredSignals.value.length === 0) return []

  const lines: any[] = []

  filteredSignals.value.forEach((signal) => {
    // 只为包含形态点的信号绘制连线
    if (signal.pattern_points && signal.pattern_points.length >= 2) {
      const points = signal.pattern_points
      
      // 连接相邻的点
      for (let i = 0; i < points.length - 1; i++) {
        const p1 = points[i]
        const p2 = points[i + 1]
        
        if (p1.index >= 0 && p1.index < props.klineData.length &&
            p2.index >= 0 && p2.index < props.klineData.length) {
          lines.push({
            coord: [[p1.index, p1.price], [p2.index, p2.price]],
            lineStyle: {
              // 🔥 修复：使用 buy/sell 而不是 bullish/bearish
              color: signal.type === 'buy' ? '#26a69a' : signal.type === 'sell' ? '#ef5350' : '#409EFF',
              width: isMobile.value ? 1.5 : 2,
              type: 'solid',
              opacity: 0.6
            }
          })
        }
      }
    }
  })

  return lines
}

// 获取关键水平标记线（带过滤）
const getKeyLevelMarkLines = () => {
  console.log('📊 [图表] 开始生成关键水平标记线')
  console.log('📊 [图表] keyLevels:', props.keyLevels)
  console.log('📊 [图表] showFilters:', props.showFilters)
  console.log('📊 [图表] selectedTheories:', selectedTheories.value)
  
  const markLines: any[] = []

  // 获取当前价格（最后一根K线的收盘价）
  const currentPrice = props.klineData.length > 0 ? props.klineData[props.klineData.length - 1][1] : 0
  console.log('📊 [图表] 当前价格:', currentPrice)

  // 🔥 过滤关键水平
  const filterLevel = (level: {value: number, theory_type: string}) => {
    if (!props.showFilters || selectedTheories.value.length === 0) {
      return true
    }
    return selectedTheories.value.includes(level.theory_type)
  }

  // 支撑位（🔥 只显示低于当前价格的）
  if (props.keyLevels.support_levels) {
    console.log('📊 [图表] 原始支撑位数量:', props.keyLevels.support_levels.length)
    const filteredSupports = props.keyLevels.support_levels
      .filter(filterLevel)
      .filter((level) => level.value < currentPrice)
    console.log('📊 [图表] 过滤后支撑位数量:', filteredSupports.length)
    
    filteredSupports.forEach((level) => {
      markLines.push({
        yAxis: level.value,
        lineStyle: {
          color: '#26a69a',
          type: 'dashed',
          width: isMobile.value ? 1 : 1.5
        },
        label: {
          formatter: `支撑: ${level.value.toFixed(2)}`,
          position: 'end',
          fontSize: isMobile.value ? 10 : 12,
          color: '#26a69a'
        }
      })
    })
  }

  // 阻力位（🔥 只显示高于当前价格的）
  if (props.keyLevels.resistance_levels) {
    console.log('📊 [图表] 原始阻力位数量:', props.keyLevels.resistance_levels.length)
    const filteredResistances = props.keyLevels.resistance_levels
      .filter(filterLevel)
      .filter((level) => level.value > currentPrice)
    console.log('📊 [图表] 过滤后阻力位数量:', filteredResistances.length)
    
    filteredResistances.forEach((level) => {
      markLines.push({
        yAxis: level.value,
        lineStyle: {
          color: '#ef5350',
          type: 'dashed',
          width: isMobile.value ? 1 : 1.5
        },
        label: {
          formatter: `阻力: ${level.value.toFixed(2)}`,
          position: 'end',
          fontSize: isMobile.value ? 10 : 12,
          color: '#ef5350'
        }
      })
    })
  }

  // 回调位
  if (props.keyLevels.retracement_levels) {
    const filteredRetracements = props.keyLevels.retracement_levels.filter(filterLevel)
    
    filteredRetracements.forEach((level) => {
      // 🔥 显示斐波那契比率标签
      const ratio = level.ratio
      const label = ratio ? `${ratio.toFixed(3)} 回调: ${level.value.toFixed(2)}` : `回调: ${level.value.toFixed(2)}`
      
      markLines.push({
        yAxis: level.value,
        lineStyle: {
          color: '#409EFF',
          type: 'dotted',
          width: isMobile.value ? 1 : 1.5
        },
        label: {
          formatter: label,
          position: 'end',
          fontSize: isMobile.value ? 10 : 12,
          color: '#409EFF'
        }
      })
    })
    
    // 🔥 标注波段高低点（只有当斐波那契被选中时才显示）
    if (filteredRetracements.length > 0) {
      const firstLevel = filteredRetracements.find((l: any) => l.metadata)
      if (firstLevel && firstLevel.metadata) {
        const { swing_high, swing_low, swing_high_date, swing_low_date } = firstLevel.metadata
        
        // 标注波段高点
        markLines.push({
          yAxis: swing_high,
          lineStyle: {
            color: '#F56C6C',
            type: 'solid',
            width: isMobile.value ? 1.5 : 2
          },
          label: {
            formatter: `波段高点: ${swing_high.toFixed(2)} (${swing_high_date})`,
            position: 'start',
            fontSize: isMobile.value ? 10 : 12,
            color: '#F56C6C'
          }
        })
        
        // 标注波段低点
        markLines.push({
          yAxis: swing_low,
          lineStyle: {
            color: '#67C23A',
            type: 'solid',
            width: isMobile.value ? 1.5 : 2
          },
          label: {
            formatter: `波段低点: ${swing_low.toFixed(2)} (${swing_low_date})`,
            position: 'start',
            fontSize: isMobile.value ? 10 : 12,
            color: '#67C23A'
          }
        })
      }
    }
  }
  
  // 扩展位
  if (props.keyLevels.extension_levels) {
    props.keyLevels.extension_levels
      .filter(filterLevel)
      .forEach((level) => {
        // 🔥 显示斐波那契比率标签
        const ratio = level.ratio
        const label = ratio ? `${ratio.toFixed(3)} 扩展: ${level.value.toFixed(2)}` : `扩展: ${level.value.toFixed(2)}`
        
        markLines.push({
          yAxis: level.value,
          lineStyle: {
            color: '#E6A23C',
            type: 'dotted',
            width: isMobile.value ? 1 : 1.5
          },
          label: {
            formatter: label,
            position: 'end',
            fontSize: isMobile.value ? 10 : 12,
            color: '#E6A23C'
          }
        })
      })
  }
  
  console.log('📊 [图表] 生成的标记线数量:', markLines.length)

  return markLines
}

// 合并关键水平标记线和形态连线
const getAllMarkLines = () => {
  return [...getKeyLevelMarkLines(), ...getPatternLines()]
}

// 🔥 计算启用的副图指标数量
const getEnabledSubChartsCount = () => {
  let count = 0
  // 成交量图
  if (props.volumeData && props.volumeData.length > 0) {
    count++
  }
  // 量价指标副图
  if (volumeIndicatorToggles.value.obv && props.volumeIndicators?.obv) count++
  if (volumeIndicatorToggles.value.ad && props.volumeIndicators?.ad) count++
  if (volumeIndicatorToggles.value.mfi && props.volumeIndicators?.mfi) count++
  if (volumeIndicatorToggles.value.cmf && props.volumeIndicators?.cmf) count++
  return count
}

// 🔥 生成grid配置（主图+副图）
const generateGridConfig = () => {
  const subChartsCount = getEnabledSubChartsCount()
  
  if (subChartsCount === 0) {
    // 只有主图
    return [{
      left: isMobile.value ? '8%' : '8%',
      right: isMobile.value ? '3%' : '8%',
      bottom: isMobile.value ? '15%' : '12%',  // 🔥 增加底部空间，避免和缩放条重叠
      top: '12%',
      containLabel: true
    }]
  }
  
  // 主图 + 副图
  const grids: any[] = []
  const subChartHeight = 15  // 每个副图高度百分比
  const bottomSpace = isMobile.value ? 15 : 12  // 🔥 底部空间（给缩放条）
  const mainChartHeight = 90 - subChartsCount * subChartHeight - bottomSpace  // 主图高度
  
  // 主图
  grids.push({
    left: isMobile.value ? '8%' : '8%',
    right: isMobile.value ? '3%' : '8%',
    top: '12%',
    height: `${mainChartHeight}%`,
    containLabel: true
  })
  
  // 副图
  for (let i = 0; i < subChartsCount; i++) {
    grids.push({
      left: isMobile.value ? '8%' : '8%',
      right: isMobile.value ? '3%' : '8%',
      top: `${12 + mainChartHeight + i * subChartHeight}%`,
      height: `${subChartHeight - 2}%`,  // 减2%留间距
      containLabel: true
    })
  }
  
  return grids
}

// 🔥 获取副图标题列表
const getSubChartTitles = () => {
  const titles: any[] = []
  
  // 主图标题
  titles.push({
    text: 'K线图',
    left: 'center',
    top: '1%',
    textStyle: {
      fontSize: isMobile.value ? 14 : 16,
      fontWeight: 'bold'
    }
  })
  
  let gridIndex = 1
  const subChartsCount = getEnabledSubChartsCount()
  const subChartHeight = 15
  const mainChartHeight = 90 - subChartsCount * subChartHeight
  
  // 成交量标题
  if (props.volumeData && props.volumeData.length > 0) {
    titles.push({
      text: '成交量',
      left: '8%',
      top: `${12 + mainChartHeight + (gridIndex - 1) * subChartHeight + 1}%`,
      textStyle: {
        fontSize: isMobile.value ? 12 : 14,
        fontWeight: 'bold',
        color: '#666'
      }
    })
    gridIndex++
  }
  
  // OBV标题
  if (volumeIndicatorToggles.value.obv && props.volumeIndicators?.obv) {
    titles.push({
      text: 'OBV - 能量潮指标',
      left: '8%',
      top: `${12 + mainChartHeight + (gridIndex - 1) * subChartHeight + 1}%`,
      textStyle: {
        fontSize: isMobile.value ? 12 : 14,
        fontWeight: 'bold',
        color: '#4ECDC4'
      }
    })
    gridIndex++
  }
  
  // AD标题
  if (volumeIndicatorToggles.value.ad && props.volumeIndicators?.ad) {
    titles.push({
      text: 'AD - 累积/派发线',
      left: '8%',
      top: `${12 + mainChartHeight + (gridIndex - 1) * subChartHeight + 1}%`,
      textStyle: {
        fontSize: isMobile.value ? 12 : 14,
        fontWeight: 'bold',
        color: '#95E1D3'
      }
    })
    gridIndex++
  }
  
  // MFI标题
  if (volumeIndicatorToggles.value.mfi && props.volumeIndicators?.mfi) {
    titles.push({
      text: 'MFI - 资金流量指标',
      left: '8%',
      top: `${12 + mainChartHeight + (gridIndex - 1) * subChartHeight + 1}%`,
      textStyle: {
        fontSize: isMobile.value ? 12 : 14,
        fontWeight: 'bold',
        color: '#F38181'
      }
    })
    gridIndex++
  }
  
  // CMF标题
  if (volumeIndicatorToggles.value.cmf && props.volumeIndicators?.cmf) {
    titles.push({
      text: 'CMF - 蔡金资金流量',
      left: '8%',
      top: `${12 + mainChartHeight + (gridIndex - 1) * subChartHeight + 1}%`,
      textStyle: {
        fontSize: isMobile.value ? 12 : 14,
        fontWeight: 'bold',
        color: '#AA96DA'
      }
    })
    gridIndex++
  }
  
  return titles
}

// 🔥 生成xAxis配置
const generateXAxisConfig = () => {
  const subChartsCount = getEnabledSubChartsCount()
  const xAxes: any[] = []
  
  // 主图x轴（不显示标签）
  xAxes.push({
    type: 'category',
    data: props.dates,
    gridIndex: 0,
    axisLabel: {
      show: false
    }
  })
  
  // 副图x轴
  for (let i = 0; i < subChartsCount; i++) {
    xAxes.push({
      type: 'category',
      data: props.dates,
      gridIndex: i + 1,
      axisLabel: {
        show: i === subChartsCount - 1,  // 只在最后一个副图显示标签
        fontSize: isMobile.value ? 10 : 12,
        rotate: isMobile.value ? 45 : 0,
        interval: 'auto',
        showMaxLabel: true,
        showMinLabel: true
      }
    })
  }
  
  return xAxes
}

// 🔥 生成yAxis配置
const generateYAxisConfig = () => {
  const subChartsCount = getEnabledSubChartsCount()
  const yAxes: any[] = []
  
  // 主图y轴（价格）
  yAxes.push({
    type: 'value',
    scale: true,
    gridIndex: 0,
    axisLabel: {
      fontSize: isMobile.value ? 10 : 12
    },
    splitLine: {
      lineStyle: {
        width: isMobile.value ? 0.5 : 1,
        opacity: isMobile.value ? 0.3 : 0.5
      }
    }
  })
  
  // 副图y轴
  for (let i = 0; i < subChartsCount; i++) {
    yAxes.push({
      type: 'value',
      scale: true,
      gridIndex: i + 1,
      axisLabel: {
        fontSize: isMobile.value ? 10 : 12,
        formatter: (value: number) => {
          // 🔥 科学计数法格式化
          const absValue = Math.abs(value)
          
          // 成交量格式化（第一个副图）
          if (i === 0 && props.volumeData && props.volumeData.length > 0) {
            if (absValue >= 100000000) {
              return `${(value / 100000000).toFixed(1)}亿手`
            } else if (absValue >= 10000) {
              return `${(value / 10000).toFixed(1)}万手`
            }
            return `${value.toFixed(0)}手`
          }
          
          // 🔥 其他指标：使用科学计数法（数值太大时）
          if (absValue >= 1000000) {
            return value.toExponential(1)  // 科学计数法，保留1位小数
          } else if (absValue >= 1000) {
            return (value / 1000).toFixed(1) + 'K'  // 千
          } else if (absValue >= 1) {
            return value.toFixed(2)  // 保留2位小数
          } else {
            return value.toFixed(4)  // 小数保留4位
          }
        }
      },
      splitLine: {
        show: false
      }
    })
  }
  
  return yAxes
}

// 🔥 生成series配置
const generateSeriesConfig = () => {
  const series: any[] = []
  let gridIndex = 0
  
  // 主图：K线
  series.push({
    name: 'K线',
    type: 'candlestick',
    data: props.klineData,
    xAxisIndex: gridIndex,
    yAxisIndex: gridIndex,
    itemStyle: {
      color: '#ef5350',
      color0: '#26a69a',
      borderColor: '#ef5350',
      borderColor0: '#26a69a',
      borderWidth: isMobile.value ? 0.5 : 1
    },
    barMaxWidth: 20,
    barMinWidth: 2,
    markPoint: {
      data: getSignalMarkPoints(),
      silent: false
    },
    markLine: {
      silent: true,
      symbol: 'none',
      data: getAllMarkLines()
    }
  })
  
  gridIndex++
  
  // 副图：成交量
  if (props.volumeData && props.volumeData.length > 0) {
    series.push({
      name: '成交量',
      type: 'bar',
      data: props.volumeData,
      xAxisIndex: gridIndex,
      yAxisIndex: gridIndex,
      itemStyle: {
        color: (params: any) => {
          const dataIndex = params.dataIndex
          if (dataIndex === 0) return '#26a69a'
          const kline = props.klineData[dataIndex]
          const prevKline = props.klineData[dataIndex - 1]
          if (!kline || !prevKline) return '#26a69a'
          return kline[1] >= prevKline[1] ? '#ef5350' : '#26a69a'
        }
      },
      markPoint: {
        data: getVolumePriceMarkPoints(),
        silent: false
      }
    })
    gridIndex++
  }
  
  // 副图：OBV（能量潮指标）
  if (volumeIndicatorToggles.value.obv && props.volumeIndicators?.obv) {
    series.push({
      name: 'OBV - 能量潮指标',
      type: 'line',
      data: props.volumeIndicators.obv,
      xAxisIndex: gridIndex,
      yAxisIndex: gridIndex,
      lineStyle: {
        color: '#4ECDC4',
        width: 2
      },
      showSymbol: false,
      smooth: true
    })
    gridIndex++
  }
  
  // 副图：AD（累积/派发线）
  if (volumeIndicatorToggles.value.ad && props.volumeIndicators?.ad) {
    series.push({
      name: 'AD - 累积/派发线',
      type: 'line',
      data: props.volumeIndicators.ad,
      xAxisIndex: gridIndex,
      yAxisIndex: gridIndex,
      lineStyle: {
        color: '#95E1D3',
        width: 2
      },
      showSymbol: false,
      smooth: true
    })
    gridIndex++
  }
  
  // 副图：MFI（资金流量指标）
  if (volumeIndicatorToggles.value.mfi && props.volumeIndicators?.mfi) {
    series.push({
      name: 'MFI - 资金流量指标',
      type: 'line',
      data: props.volumeIndicators.mfi,
      xAxisIndex: gridIndex,
      yAxisIndex: gridIndex,
      lineStyle: {
        color: '#F38181',
        width: 2
      },
      showSymbol: false,
      smooth: true,
      markLine: {
        silent: true,
        symbol: 'none',
        data: [
          { 
            yAxis: 80, 
            lineStyle: { color: '#ef5350', type: 'dashed', width: 1 }, 
            label: { 
              formatter: '超买(80)', 
              position: 'end',
              fontSize: isMobile.value ? 10 : 12,
              color: '#ef5350'
            } 
          },
          { 
            yAxis: 20, 
            lineStyle: { color: '#26a69a', type: 'dashed', width: 1 }, 
            label: { 
              formatter: '超卖(20)', 
              position: 'end',
              fontSize: isMobile.value ? 10 : 12,
              color: '#26a69a'
            } 
          }
        ]
      }
    })
    gridIndex++
  }
  
  // 副图：CMF（蔡金资金流量）
  if (volumeIndicatorToggles.value.cmf && props.volumeIndicators?.cmf) {
    series.push({
      name: 'CMF - 蔡金资金流量',
      type: 'line',
      data: props.volumeIndicators.cmf,
      xAxisIndex: gridIndex,
      yAxisIndex: gridIndex,
      lineStyle: {
        color: '#AA96DA',
        width: 2
      },
      showSymbol: false,
      smooth: true,
      markLine: {
        silent: true,
        symbol: 'none',
        data: [
          { 
            yAxis: 0, 
            lineStyle: { color: '#999', type: 'solid', width: 1 }, 
            label: { 
              formatter: '0轴', 
              position: 'end',
              fontSize: isMobile.value ? 10 : 12,
              color: '#999'
            } 
          }
        ]
      }
    })
    gridIndex++
  }
  
  return series
}

// 图表配置
const getChartOption = (): EChartsOption => {
  const grids = generateGridConfig()
  const xAxes = generateXAxisConfig()
  const yAxes = generateYAxisConfig()
  const series = generateSeriesConfig()
  const subChartsCount = getEnabledSubChartsCount()
  const titles = getSubChartTitles()  // 🔥 获取副图标题
  
  // 生成xAxisIndex数组（用于dataZoom）
  const xAxisIndices = Array.from({ length: grids.length }, (_, i) => i)
  
  // 🔥 生成图例配置
  const legendData: string[] = ['K线']
  
  return {
    title: titles,  // 🔥 使用多个标题
    // 🔥 添加图例
    legend: {
      data: legendData,
      top: '1%',
      right: '10%',
      textStyle: {
        fontSize: isMobile.value ? 12 : 14
      },
      itemWidth: 20,
      itemHeight: 12
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross'
      },
      confine: true,  // 🔥 限制在图表区域内
      triggerOn: 'mousemove|click',
      showDelay: 0,
      hideDelay: 3000,  // 🔥 3秒后消失
      enterable: true,  // 🔥 允许鼠标进入tooltip
      alwaysShowContent: false,
      transitionDuration: 0,
      padding: [12, 16],
      borderWidth: 2,
      borderColor: 'rgba(64, 158, 255, 0.5)',
      backgroundColor: 'rgba(255, 255, 255, 0.98)',
      extraCssText: 'box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15); border-radius: 8px; pointer-events: auto;',
      textStyle: {
        fontSize: isMobile.value ? 12 : 14,
        color: '#333'
      },
      formatter: (params: any) => {
        if (!params || params.length === 0) return ''
        
        const param = params[0]
        const dataIndex = param.dataIndex
        const date = props.dates[dataIndex]
        
        // 🔥 直接从 props.klineData 获取 K线数据
        const klineItem = props.klineData[dataIndex]
        if (!klineItem || !Array.isArray(klineItem)) {
          return `<div style="padding: 8px;">${date}</div>`
        }
        
        // 🔥 K线数据格式：[open, close, low, high]
        const open = klineItem[0]
        const close = klineItem[1]
        const low = klineItem[2]
        const high = klineItem[3]
        
        // 获取成交量
        const volume = props.volumeData && props.volumeData[dataIndex] ? props.volumeData[dataIndex] : null
        
        // 查找该日期的所有信号
        const signalsAtDate = filteredSignals.value.filter(signal => {
          if (!signal.timestamp) return false
          const normalizedTimestamp = normalizeDate(signal.timestamp)
          const normalizedDate = normalizeDate(date)
          return normalizedTimestamp === normalizedDate
        })
        
        let tooltipHtml = `
          <div style="padding: 8px;">
            <div style="margin-bottom: 8px; font-weight: bold;">${date}</div>
            <div style="margin-bottom: 4px;">开盘: ${open?.toFixed(2) || '-'}</div>
            <div style="margin-bottom: 4px;">收盘: ${close?.toFixed(2) || '-'}</div>
            <div style="margin-bottom: 4px;">最低: ${low?.toFixed(2) || '-'}</div>
            <div style="margin-bottom: 4px;">最高: ${high?.toFixed(2) || '-'}</div>
        `
        
        // 添加成交量信息
        if (volume !== null) {
          const volumeStr = volume >= 100000000 
            ? `${(volume / 100000000).toFixed(2)}亿手` 
            : volume >= 10000 
            ? `${(volume / 10000).toFixed(2)}万手` 
            : `${volume.toFixed(0)}手`
          tooltipHtml += `<div style="margin-bottom: 4px;">成交量: ${volumeStr}</div>`
        }
        
        // 🔥 添加量价指标信息
        if (props.volumeIndicators) {
          if (volumeIndicatorToggles.value.obv && props.volumeIndicators.obv && props.volumeIndicators.obv[dataIndex]) {
            tooltipHtml += `<div style="margin-bottom: 4px;">OBV: ${props.volumeIndicators.obv[dataIndex].toFixed(0)}</div>`
          }
          if (volumeIndicatorToggles.value.ad && props.volumeIndicators.ad && props.volumeIndicators.ad[dataIndex]) {
            tooltipHtml += `<div style="margin-bottom: 4px;">AD: ${props.volumeIndicators.ad[dataIndex].toFixed(0)}</div>`
          }
          if (volumeIndicatorToggles.value.mfi && props.volumeIndicators.mfi && props.volumeIndicators.mfi[dataIndex]) {
            tooltipHtml += `<div style="margin-bottom: 4px;">MFI: ${props.volumeIndicators.mfi[dataIndex].toFixed(2)}</div>`
          }
          if (volumeIndicatorToggles.value.cmf && props.volumeIndicators.cmf && props.volumeIndicators.cmf[dataIndex]) {
            tooltipHtml += `<div style="margin-bottom: 4px;">CMF: ${props.volumeIndicators.cmf[dataIndex].toFixed(4)}</div>`
          }
        }
        
        // 添加信号信息
        if (signalsAtDate.length > 0) {
          tooltipHtml += `<div style="margin-top: 12px; padding-top: 8px; border-top: 1px solid #eee;">`
          tooltipHtml += `<div style="font-weight: bold; margin-bottom: 8px; color: #409EFF;">技术信号 (${signalsAtDate.length})</div>`
          
          // 🔥 紧凑显示：每个信号一行，理由放在括号里
          signalsAtDate.forEach(signal => {
            const signalColor = signal.type === 'buy' ? '#26a69a' : signal.type === 'sell' ? '#ef5350' : '#409EFF'
            const signalLabel = signal.type === 'buy' ? '买入' : signal.type === 'sell' ? '卖出' : '中性'
            
            tooltipHtml += `
              <div style="margin-bottom: 6px; font-size: 13px; line-height: 1.5;">
                <span style="display: inline-block; width: 6px; height: 6px; border-radius: 50%; background: ${signalColor}; margin-right: 6px; vertical-align: middle;"></span>
                <span style="font-weight: bold; color: ${signalColor};">${signalLabel}</span>
                <span style="color: #999; font-size: 12px; margin-left: 4px;">强度${signal.strength.toFixed(0)}%</span>
                <span style="color: #666; margin-left: 6px;">(${signal.description})</span>
              </div>
            `
          })
          
          tooltipHtml += `</div>`
        }
        
        tooltipHtml += `</div>`
        
        return tooltipHtml
      }
    },
    grid: grids,
    xAxis: xAxes,
    yAxis: yAxes,
    dataZoom: [
      {
        type: 'inside',
        xAxisIndex: xAxisIndices,
        start: 0,
        end: 100,
        zoomOnMouseWheel: true,
        moveOnMouseMove: true,
        zoomLock: false
      },
      {
        type: 'slider',
        show: true,
        xAxisIndex: xAxisIndices,
        start: 0,
        end: 100,
        height: isMobile.value ? 25 : 30,
        bottom: isMobile.value ? 8 : 10,
        handleSize: '100%',
        textStyle: {
          fontSize: isMobile.value ? 10 : 12
        },
        borderColor: 'transparent',
        fillerColor: 'rgba(64, 158, 255, 0.2)',
        handleStyle: {
          color: '#409EFF'
        }
      }
    ],
    series: series
  }
}

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  chartInstance = echarts.init(chartRef.value)
  const option = getChartOption()
  
  // 🔥 调试：打印tooltip配置
  console.log('📊 [Tooltip] 配置:', {
    triggerOn: option.tooltip?.triggerOn,
    hideDelay: option.tooltip?.hideDelay,
    enterable: option.tooltip?.enterable,
    transitionDuration: option.tooltip?.transitionDuration
  })
  
  // 🔥 使用 notMerge: true 完全替换配置
  chartInstance.setOption(option, { notMerge: true })
  
  // 🔥 绑定点击事件
  bindClickEvent()
  
  setTimeout(() => {
    if (chartInstance) {
      chartInstance.resize()
    }
  }, 100)
}

// 🔥 绑定点击事件
const bindClickEvent = () => {
  if (!chartInstance) return
  
  // 先移除旧的事件监听
  chartInstance.off('click')
  
  // 添加新的点击事件监听
  chartInstance.on('click', (params: any) => {
    console.log('📊 图表点击事件:', params)
    console.log('📊 componentType:', params.componentType)
    console.log('📊 seriesType:', params.seriesType)
    console.log('📊 dataIndex:', params.dataIndex)
    console.log('📊 dates长度:', props.dates.length)
    console.log('📊 filteredSignals长度:', filteredSignals.value.length)
    
    // 如果点击的是K线、成交量或其他series
    if (params.componentType === 'series' && params.dataIndex !== undefined) {
      const dataIndex = params.dataIndex
      console.log('📊 点击的dataIndex:', dataIndex)
      
      if (dataIndex >= 0 && dataIndex < props.dates.length) {
        const clickedDate = props.dates[dataIndex]
        console.log('📊 点击的日期:', clickedDate)
        
        // 查找该日期的所有信号
        const signalsAtDate = filteredSignals.value.filter(signal => {
          if (!signal.timestamp) return false
          const normalizedTimestamp = normalizeDate(signal.timestamp)
          const normalizedDate = normalizeDate(clickedDate)
          const match = normalizedTimestamp === normalizedDate
          if (match) {
            console.log('📊 找到匹配信号:', signal.description)
          }
          return match
        })
        
        console.log('📊 该日期的信号数量:', signalsAtDate.length)
        
        if (signalsAtDate.length > 0) {
          selectedDate.value = clickedDate
          selectedDateSignals.value = signalsAtDate
          console.log('✅ 设置选中日期:', clickedDate, '信号数量:', signalsAtDate.length)
          console.log('✅ selectedDateSignals.value:', selectedDateSignals.value)
        } else {
          console.log('⚠️ 该日期没有信号:', clickedDate)
          // 🔥 即使没有信号，也显示一个提示
          selectedDate.value = clickedDate
          selectedDateSignals.value = []
        }
      } else {
        console.log('❌ dataIndex超出范围:', dataIndex, '/', props.dates.length)
      }
    } else {
      console.log('⚠️ 不是series点击或没有dataIndex')
    }
  })
}

// 更新图表
const updateChart = () => {
  if (chartInstance) {
    // 🔥 使用 notMerge: true 完全替换配置，避免重复渲染
    chartInstance.setOption(getChartOption(), { notMerge: true })
    // 🔥 重新绑定点击事件
    bindClickEvent()
    setTimeout(() => {
      if (chartInstance) {
        chartInstance.resize()
      }
    }, 50)
  }
}

// 响应式调整
const handleResize = () => {
  if (chartInstance) {
    chartInstance.resize()
    updateChart()
  }
}

// 监听数据变化
watch(() => [props.klineData, props.volumeData, props.signals, props.keyLevels], () => {
  updateChart()
}, { deep: true })

watch(isMobile, () => {
  updateChart()
})

onMounted(() => {
  console.log('📊 [图表] 组件已挂载')
  console.log('📊 [图表] chartRef.value:', chartRef.value)
  console.log('📊 [图表] klineData长度:', props.klineData?.length)
  console.log('📊 [图表] dates长度:', props.dates?.length)
  
  initChart()
  window.addEventListener('resize', handleResize)
  
  // 🔥 监听量价分析勾选事件，自动显示/隐藏量价指标
  const handleVolumePriceToggle = (event: any) => {
    const enabled = event.detail.enabled
    console.log('📊 [图表] 量价分析勾选状态:', enabled)
    
    if (enabled) {
      // 自动勾选所有量价指标
      volumeIndicatorToggles.value.obv = true
      volumeIndicatorToggles.value.ad = true
      volumeIndicatorToggles.value.mfi = true
      volumeIndicatorToggles.value.cmf = true
    } else {
      // 自动取消勾选所有量价指标
      volumeIndicatorToggles.value.obv = false
      volumeIndicatorToggles.value.ad = false
      volumeIndicatorToggles.value.mfi = false
      volumeIndicatorToggles.value.cmf = false
    }
    
    // 更新图表
    updateChart()
  }
  
  window.addEventListener('volume-price-toggle', handleVolumePriceToggle)
  
  if (chartRef.value) {
    const resizeObserver = new ResizeObserver(() => {
      if (chartInstance) {
        chartInstance.resize()
      }
    })
    resizeObserver.observe(chartRef.value)
    
    onUnmounted(() => {
      resizeObserver.disconnect()
      window.removeEventListener('volume-price-toggle', handleVolumePriceToggle)
    })
  }
})

// 🔥 打开全屏
const openFullscreen = () => {
  fullscreenVisible.value = true
}

// 🔥 对话框打开后的回调
const handleDialogOpened = () => {
  console.log('📊 [全屏] 对话框已打开')
  console.log('📊 [全屏] fullscreenChartRef.value:', fullscreenChartRef.value)
  console.log('📊 [全屏] klineData长度:', props.klineData.length)
  console.log('📊 [全屏] dates长度:', props.dates.length)
  
  // 🔥 使用 nextTick 确保 DOM 完全渲染
  nextTick(() => {
    console.log('📊 [全屏] nextTick 后 fullscreenChartRef.value:', fullscreenChartRef.value)
    
    // 🔥 增加延迟时间到 500ms，确保动画完成和容器尺寸计算完成
    setTimeout(() => {
      console.log('📊 [全屏] 延迟后开始初始化图表')
      initFullscreenChart()
    }, 500)  // 🔥 从 300ms 增加到 500ms
  })
}

// 🔥 对话框关闭后的回调
const handleDialogClosed = () => {
  console.log('📊 [全屏] 对话框已关闭')
  // 销毁全屏图表实例
  if (fullscreenChartInstance) {
    fullscreenChartInstance.dispose()
    fullscreenChartInstance = null
    console.log('📊 [全屏] 图表实例已销毁')
  }
}

// 🔥 初始化全屏图表
const initFullscreenChart = () => {
  console.log('📊 [全屏] ========== 开始初始化全屏图表 ==========')
  console.log('📊 [全屏] fullscreenChartRef.value:', fullscreenChartRef.value)
  console.log('📊 [全屏] klineData长度:', props.klineData.length)
  console.log('📊 [全屏] dates长度:', props.dates.length)
  console.log('📊 [全屏] selectedTheories:', selectedTheories.value)
  console.log('📊 [全屏] volumeIndicatorToggles:', volumeIndicatorToggles.value)
  
  if (!fullscreenChartRef.value) {
    console.error('❌ [全屏] fullscreenChartRef.value 不存在')
    return
  }
  
  // 🔥 强制设置容器尺寸
  fullscreenChartRef.value.style.width = '100%'
  fullscreenChartRef.value.style.height = '550px'
  fullscreenChartRef.value.style.minHeight = '500px'
  
  // 🔥 检查容器尺寸
  const rect = fullscreenChartRef.value.getBoundingClientRect()
  console.log('📊 [全屏] 容器尺寸:', {
    width: rect.width,
    height: rect.height,
    offsetWidth: fullscreenChartRef.value.offsetWidth,
    offsetHeight: fullscreenChartRef.value.offsetHeight,
    clientWidth: fullscreenChartRef.value.clientWidth,
    clientHeight: fullscreenChartRef.value.clientHeight
  })
  
  if (rect.width === 0 || rect.height === 0) {
    console.error('❌ [全屏] 容器尺寸为0，无法初始化图表')
    console.error('❌ [全屏] 容器样式:', window.getComputedStyle(fullscreenChartRef.value))
    return
  }
  
  // 销毁旧实例
  if (fullscreenChartInstance) {
    console.log('📊 [全屏] 销毁旧实例')
    fullscreenChartInstance.dispose()
    fullscreenChartInstance = null
  }
  
  // 创建新实例
  console.log('📊 [全屏] 创建新实例')
  try {
    fullscreenChartInstance = echarts.init(fullscreenChartRef.value)
    console.log('📊 [全屏] 图表实例已创建:', fullscreenChartInstance)
  } catch (error) {
    console.error('❌ [全屏] 创建图表实例失败:', error)
    return
  }
  
  // 获取图表配置
  const option = getChartOption()
  console.log('📊 [全屏] 图表配置:', {
    hasTitle: !!option.title,
    hasGrid: !!option.grid,
    hasSeries: !!option.series,
    seriesCount: Array.isArray(option.series) ? option.series.length : 0,
    gridCount: Array.isArray(option.grid) ? option.grid.length : 0
  })
  
  // 🔥 设置图表配置（使用 notMerge: true 完全替换）
  try {
    fullscreenChartInstance.setOption(option, { notMerge: true })
    console.log('📊 [全屏] 图表配置已设置')
  } catch (error) {
    console.error('❌ [全屏] 设置图表配置失败:', error)
    return
  }
  
  // 🔥 延迟调整图表大小
  setTimeout(() => {
    if (fullscreenChartInstance) {
      console.log('📊 [全屏] 调整图表大小')
      try {
        fullscreenChartInstance.resize()
        console.log('📊 [全屏] 图表大小已调整')
        console.log('📊 [全屏] ========== 全屏图表初始化完成 ==========')
      } catch (error) {
        console.error('❌ [全屏] 调整图表大小失败:', error)
      }
    }
  }, 100)
}

// 🔥 更新全屏图表
const updateFullscreenChart = () => {
  if (fullscreenChartInstance) {
    // 🔥 使用 notMerge: true 完全替换配置，避免重复渲染
    fullscreenChartInstance.setOption(getChartOption(), { notMerge: true })
    setTimeout(() => {
      if (fullscreenChartInstance) {
        fullscreenChartInstance.resize()
      }
    }, 50)
  }
  // 同时更新主图表
  updateChart()
}

// 🔥 监听全屏对话框关闭
watch(fullscreenVisible, (visible) => {
  if (!visible && fullscreenChartInstance) {
    fullscreenChartInstance.dispose()
    fullscreenChartInstance = null
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
  if (fullscreenChartInstance) {
    fullscreenChartInstance.dispose()
    fullscreenChartInstance = null
  }
})

// 🔥 暴露方法给父组件
defineExpose({
  openFullscreen
})
</script>

<style lang="scss" scoped>
.technical-analysis-chart {
  width: 100%;
  overflow: hidden;
  margin: 0;
  padding: 0;
  
  .pattern-filters {
    padding: 12px 16px;
    background: rgba(0, 0, 0, 0.02);
    border-radius: 8px;
    margin-bottom: 16px;
    
    html.dark & {
      background: rgba(255, 255, 255, 0.03);
    }
    
    :deep(.el-checkbox-group) {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
    }
    
    .filter-checkbox {
      margin-right: 0;
      
      :deep(.el-checkbox__label) {
        font-size: 14px;
        color: var(--el-text-color-primary);
      }
    }
    
    @media (max-width: 768px) {
      padding: 8px 12px;
      
      :deep(.el-checkbox-group) {
        gap: 8px;
      }
      
      .filter-checkbox {
        :deep(.el-checkbox__label) {
          font-size: 13px;
        }
      }
    }
  }
  
  // 🔥 量价指标切换开关样式
  .indicator-toggles {
    padding: 12px 16px;
    background: rgba(64, 158, 255, 0.05);
    border-radius: 8px;
    margin-bottom: 16px;
    border: 1px solid rgba(64, 158, 255, 0.2);
    position: relative;  // 🔥 相对定位，用于放置全屏按钮
    
    html.dark & {
      background: rgba(64, 158, 255, 0.08);
      border-color: rgba(64, 158, 255, 0.3);
    }
    
    .toggles-header {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 12px;
      font-weight: 600;
      font-size: 14px;
      color: #409EFF;
      
      .el-icon {
        font-size: 16px;
      }
    }
    
    .toggles-content {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      
      :deep(.el-checkbox) {
        margin-right: 0;
        
        .el-checkbox__label {
          font-size: 14px;
          font-weight: 500;
          color: var(--el-text-color-primary);
        }
        
        .el-checkbox__input.is-checked + .el-checkbox__label {
          color: #409EFF;
        }
      }
    }
    
    @media (max-width: 768px) {
      padding: 10px 12px;
      
      .toggles-header {
        font-size: 13px;
        margin-bottom: 10px;
        
        .el-icon {
          font-size: 14px;
        }
      }
      
      .toggles-content {
        gap: 12px;
        
        :deep(.el-checkbox .el-checkbox__label) {
          font-size: 13px;
        }
      }
      
      .fullscreen-btn {
        top: 6px;
        right: 6px;
      }
    }
  }
  
  .chart-container {
    width: 100%;
    height: v-bind(height);
    min-height: 400px;
    margin: 0;
    padding: 0;
    
    @media (max-width: 768px) {
      min-height: 350px;
      max-width: 100%;
    }
  }
  
  // 🔥 信号详情面板
  .signals-panel {
    margin-top: 16px;
    padding: 16px;
    background: rgba(64, 158, 255, 0.05);
    border: 1px solid rgba(64, 158, 255, 0.2);
    border-radius: 12px;
    max-height: 400px;
    overflow-y: auto;
    
    html.dark & {
      background: rgba(64, 158, 255, 0.08);
      border-color: rgba(64, 158, 255, 0.3);
    }
    
    .signals-panel-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 16px;
      padding-bottom: 12px;
      border-bottom: 2px solid rgba(64, 158, 255, 0.2);
      
      .header-left {
        display: flex;
        align-items: center;
        gap: 8px;
        font-weight: 600;
        font-size: 15px;
        color: #409EFF;
        
        .el-icon {
          font-size: 18px;
        }
      }
    }
    
    .signals-panel-content {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    
    .signal-item {
      padding: 12px;
      background: white;
      border-radius: 8px;
      border-left: 4px solid #409EFF;
      transition: all 0.3s ease;
      
      html.dark & {
        background: rgba(255, 255, 255, 0.05);
      }
      
      &.signal-buy {
        border-left-color: #26a69a;
        
        &:hover {
          background: rgba(38, 166, 154, 0.05);
          
          html.dark & {
            background: rgba(38, 166, 154, 0.1);
          }
        }
      }
      
      &.signal-sell {
        border-left-color: #ef5350;
        
        &:hover {
          background: rgba(239, 83, 80, 0.05);
          
          html.dark & {
            background: rgba(239, 83, 80, 0.1);
          }
        }
      }
      
      &:hover {
        transform: translateX(4px);
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
      }
      
      .signal-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 8px;
        
        .signal-type {
          display: flex;
          align-items: center;
          gap: 8px;
          
          .signal-icon {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 24px;
            height: 24px;
            border-radius: 50%;
            font-size: 14px;
            font-weight: bold;
            
            &.icon-buy {
              background: rgba(38, 166, 154, 0.2);
              color: #26a69a;
            }
            
            &.icon-sell {
              background: rgba(239, 83, 80, 0.2);
              color: #ef5350;
            }
          }
          
          .signal-label {
            font-weight: 600;
            font-size: 14px;
          }
        }
      }
      
      .signal-description {
        font-size: 13px;
        color: var(--el-text-color-regular);
        line-height: 1.6;
        margin-bottom: 8px;
      }
      
      .signal-theory {
        display: flex;
        gap: 6px;
      }
    }
    
    // 🔥 自定义滚动条
    &::-webkit-scrollbar {
      width: 6px;
    }
    
    &::-webkit-scrollbar-track {
      background: rgba(0, 0, 0, 0.05);
      border-radius: 3px;
      
      html.dark & {
        background: rgba(255, 255, 255, 0.05);
      }
    }
    
    &::-webkit-scrollbar-thumb {
      background: rgba(64, 158, 255, 0.3);
      border-radius: 3px;
      
      &:hover {
        background: rgba(64, 158, 255, 0.5);
      }
    }
    
    @media (max-width: 768px) {
      padding: 12px;
      max-height: 300px;
      
      .signals-panel-header {
        .header-left {
          font-size: 14px;
          
          .el-icon {
            font-size: 16px;
          }
        }
      }
      
      .signal-item {
        padding: 10px;
        
        .signal-header {
          .signal-type {
            .signal-icon {
              width: 20px;
              height: 20px;
              font-size: 12px;
            }
            
            .signal-label {
              font-size: 13px;
            }
          }
        }
        
        .signal-description {
          font-size: 12px;
        }
      }
    }
  }
  
  // 🔥 滑入动画
  .slide-up-enter-active,
  .slide-up-leave-active {
    transition: all 0.3s ease;
  }
  
  .slide-up-enter-from {
    opacity: 0;
    transform: translateY(20px);
  }
  
  .slide-up-leave-to {
    opacity: 0;
    transform: translateY(-20px);
  }
  
  // 🔥 放大弹窗样式（Modal模式）
  :deep(.chart-modal-dialog) {
    // 🔥 对话框动画
    .el-dialog {
      animation: modalZoomIn 0.3s cubic-bezier(0.23, 1, 0.32, 1);
      border-radius: 16px;
      overflow: hidden;
      box-shadow: 0 12px 48px rgba(0, 0, 0, 0.15);
      
      html.dark & {
        box-shadow: 0 12px 48px rgba(0, 0, 0, 0.4);
      }
    }
    
    .el-dialog__header {
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      color: white;
      padding: 20px 24px;
      border-radius: 0;
      margin: 0;
      
      .el-dialog__title {
        color: white;
        font-weight: 600;
        font-size: 18px;
      }
      
      .el-dialog__headerbtn {
        top: 16px !important;
        right: 20px !important;
        width: 48px !important;  // 🔥 增大按钮尺寸
        height: 48px !important;
        background: rgba(239, 83, 80, 0.9) !important;  // 🔥 红色背景
        border-radius: 50% !important;
        transition: all 0.3s ease !important;
        
        &:hover {
          background: #ef5350 !important;  // 🔥 悬停时更红
          transform: scale(1.1) !important;  // 🔥 悬停时放大
        }
        
        .el-dialog__close {
          color: white !important;
          font-size: 28px !important;  // 🔥 增大X图标
          font-weight: bold !important;
          
          &:hover {
            color: white !important;
          }
        }
      }
    }
    
    .el-dialog__body {
      padding: 24px;
      height: 700px;  // 🔥 增加高度到700px
      min-height: 650px;
      background: var(--el-bg-color);
      display: flex;  // 🔥 使用flex布局
      flex-direction: column;  // 🔥 垂直排列
      overflow: hidden;  // 🔥 防止滚动条
      
      // 🔥 弹窗内容容器
      .modal-content {
        display: flex;
        flex-direction: column;
        height: 100%;
        gap: 12px;  // 🔥 减小间距
        overflow: hidden;  // 🔥 防止滚动条
      }
      
      // 🔥 自定义滚动条样式
      &::-webkit-scrollbar {
        width: 8px;
      }
      
      &::-webkit-scrollbar-track {
        background: rgba(0, 0, 0, 0.05);
        border-radius: 4px;
        
        html.dark & {
          background: rgba(255, 255, 255, 0.05);
        }
      }
      
      &::-webkit-scrollbar-thumb {
        background: rgba(0, 0, 0, 0.2);
        border-radius: 4px;
        
        &:hover {
          background: rgba(0, 0, 0, 0.3);
        }
        
        html.dark & {
          background: rgba(255, 255, 255, 0.2);
          
          &:hover {
            background: rgba(255, 255, 255, 0.3);
          }
        }
      }
    }
  }
  
  // 🔥 弹窗模式下的形态过滤器（更紧凑）
  .modal-content .pattern-filters {
    padding: 10px 14px;
    margin-bottom: 0;  // 🔥 去掉底部边距，由gap控制
    
    :deep(.el-checkbox-group) {
      gap: 10px;
    }
    
    .filter-checkbox {
      :deep(.el-checkbox__label) {
        font-size: 13px;
      }
    }
  }
  
  // 🔥 弹窗模式下的量价指标开关
  .modal-toggles {
    margin-bottom: 0;  // 🔥 去掉底部边距，由gap控制
    padding: 12px 16px;  // 🔥 减小内边距
    background: rgba(64, 158, 255, 0.08);
    border: 1px solid rgba(64, 158, 255, 0.25);
    border-radius: 12px;
    animation: slideDown 0.3s ease-out 0.1s both;
    
    html.dark & {
      background: rgba(64, 158, 255, 0.12);
      border-color: rgba(64, 158, 255, 0.35);
    }
    
    .toggles-header {
      font-size: 14px;  // 🔥 减小字体
      margin-bottom: 10px;  // 🔥 减小间距
      
      .el-icon {
        font-size: 15px;  // 🔥 减小图标
      }
    }
    
    .toggles-content {
      gap: 14px;  // 🔥 减小间距
      
      :deep(.el-checkbox .el-checkbox__label) {
        font-size: 13px;  // 🔥 减小字体
      }
    }
  }
  
  .modal-chart-container {
    width: 100%;
    height: 550px;  // 🔥 设置固定高度
    flex: 1;  // 🔥 占据剩余空间
    min-height: 500px;
    background: var(--el-bg-color);
    border: 1px solid rgba(0, 0, 0, 0.1);
    border-radius: 8px;
    position: relative;
    overflow: hidden;  // 🔥 防止溢出
    
    html.dark & {
      border-color: rgba(255, 255, 255, 0.1);
    }
    
    @media (max-width: 768px) {
      height: 450px !important;
      min-height: 400px;
    }
  }
  
  // 🔥 动画定义
  @keyframes modalZoomIn {
    from {
      opacity: 0;
      transform: scale(0.9) translateY(-20px);
    }
    to {
      opacity: 1;
      transform: scale(1) translateY(0);
    }
  }
  
  @keyframes slideDown {
    from {
      opacity: 0;
      transform: translateY(-10px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }
  
  @keyframes chartFadeIn {
    from {
      opacity: 0;
      transform: translateY(10px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }
}

@media (max-width: 768px) {
  .technical-analysis-chart {
    transform: translateZ(0);
    -webkit-transform: translateZ(0);
    -webkit-overflow-scrolling: touch;
    user-select: none;
    -webkit-user-select: none;
  }
}
</style>
