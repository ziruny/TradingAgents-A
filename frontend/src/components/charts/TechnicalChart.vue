<template>
  <div class="technical-chart">
    <div ref="chartRef" class="chart-container"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch, computed } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import { useBreakpoint } from '@/composables/useBreakpoint'

interface Props {
  type: 'kline' | 'macd' | 'rsi' | 'kdj' | 'ma'
  data: any
  height?: string
  title?: string
}

const props = withDefaults(defineProps<Props>(), {
  height: '400px',
  title: ''
})

const chartRef = ref<HTMLElement>()
let chartInstance: echarts.ECharts | null = null

const { isMobile } = useBreakpoint()

// 图表配置
const getChartOption = (): EChartsOption => {
  const baseOption: EChartsOption = {
    title: {
      text: props.title,
      left: 'center',
      textStyle: {
        fontSize: isMobile.value ? 14 : 16,
        fontWeight: 'bold'
      }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross'
      },
      // 移动端优化：更大的触摸区域
      confine: true,
      textStyle: {
        fontSize: isMobile.value ? 12 : 14
      }
    },
    grid: {
      left: isMobile.value ? '8%' : '8%',
      right: isMobile.value ? '3%' : '8%',
      bottom: isMobile.value ? '22%' : '10%',
      top: props.title ? '12%' : '8%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: props.data.dates || [],
      axisLabel: {
        fontSize: isMobile.value ? 10 : 12,
        rotate: isMobile.value ? 45 : 0,
        // 自动间隔显示标签
        interval: 'auto',
        showMaxLabel: true,
        showMinLabel: true
      },
      axisLine: {
        lineStyle: {
          width: isMobile.value ? 1 : 1
        }
      }
    },
    yAxis: {
      type: 'value',
      scale: true,
      axisLabel: {
        fontSize: isMobile.value ? 10 : 12,
        // 移动端格式化数字，显示更短
        formatter: (value: number) => {
          if (isMobile.value) {
            if (Math.abs(value) >= 1000) {
              return (value / 1000).toFixed(1) + 'K'
            }
            return value.toFixed(2)
          }
          return value.toString()
        }
      },
      splitLine: {
        lineStyle: {
          width: isMobile.value ? 0.5 : 1,
          opacity: isMobile.value ? 0.3 : 0.5
        }
      }
    },
    // 数据缩放配置
    dataZoom: isMobile.value ? [
      {
        type: 'inside',
        start: 0,
        end: 100,
        zoomOnMouseWheel: false,
        moveOnMouseMove: true,
        zoomLock: false
      },
      {
        type: 'slider',
        show: true,
        start: 0,
        end: 100,
        height: 25,
        bottom: 8,
        handleSize: '100%',
        textStyle: {
          fontSize: 10
        },
        borderColor: 'transparent',
        fillerColor: 'rgba(64, 158, 255, 0.2)',
        handleStyle: {
          color: '#409EFF'
        }
      }
    ] : undefined
  }

  // 根据类型添加特定配置
  switch (props.type) {
    case 'kline':
      return {
        ...baseOption,
        series: [
          {
            name: 'K线',
            type: 'candlestick',
            data: props.data.klineData || [],
            itemStyle: {
              color: '#ef5350',
              color0: '#26a69a',
              borderColor: '#ef5350',
              borderColor0: '#26a69a',
              borderWidth: isMobile.value ? 0.5 : 1
            },
            // 不设置barWidth，让ECharts自动计算
            barMaxWidth: 20,
            barMinWidth: 2
          }
        ]
      }

    case 'macd':
      return {
        ...baseOption,
        legend: {
          data: ['DIF', 'DEA', 'MACD'],
          top: props.title ? '8%' : '5%',
          textStyle: {
            fontSize: isMobile.value ? 11 : 12
          },
          itemGap: isMobile.value ? 8 : 10,
          itemWidth: isMobile.value ? 20 : 25,
          itemHeight: isMobile.value ? 10 : 14
        },
        series: [
          {
            name: 'DIF',
            type: 'line',
            data: props.data.dif || [],
            smooth: true,
            lineStyle: { width: isMobile.value ? 1 : 1.5 },
            itemStyle: { color: '#2196F3' },
            showSymbol: !isMobile.value
          },
          {
            name: 'DEA',
            type: 'line',
            data: props.data.dea || [],
            smooth: true,
            lineStyle: { width: isMobile.value ? 1 : 1.5 },
            itemStyle: { color: '#FF9800' },
            showSymbol: !isMobile.value
          },
          {
            name: 'MACD',
            type: 'bar',
            data: props.data.macd || [],
            itemStyle: {
              color: (params: any) => {
                return params.value >= 0 ? '#ef5350' : '#26a69a'
              }
            },
            barMaxWidth: 20,
            barMinWidth: 2
          }
        ]
      }

    case 'rsi':
      return {
        ...baseOption,
        legend: {
          data: ['RSI'],
          top: props.title ? '8%' : '5%',
          textStyle: {
            fontSize: isMobile.value ? 11 : 12
          },
          itemGap: isMobile.value ? 8 : 10,
          itemWidth: isMobile.value ? 20 : 25,
          itemHeight: isMobile.value ? 10 : 14
        },
        yAxis: {
          ...baseOption.yAxis,
          min: 0,
          max: 100,
          splitLine: {
            lineStyle: {
              type: 'dashed',
              width: isMobile.value ? 0.5 : 1
            }
          }
        },
        series: [
          {
            name: 'RSI',
            type: 'line',
            data: props.data.rsi || [],
            smooth: true,
            lineStyle: { width: isMobile.value ? 1.5 : 2 },
            itemStyle: { color: '#9C27B0' },
            showSymbol: !isMobile.value,
            markLine: {
              silent: true,
              symbol: 'none',
              data: [
                { yAxis: 70, lineStyle: { color: '#ef5350', type: 'dashed', width: isMobile.value ? 0.5 : 1 } },
                { yAxis: 30, lineStyle: { color: '#26a69a', type: 'dashed', width: isMobile.value ? 0.5 : 1 } }
              ],
              label: {
                fontSize: isMobile.value ? 10 : 12
              }
            }
          }
        ]
      }

    case 'kdj':
      return {
        ...baseOption,
        legend: {
          data: ['K', 'D', 'J'],
          top: props.title ? '8%' : '5%',
          textStyle: {
            fontSize: isMobile.value ? 11 : 12
          },
          itemGap: isMobile.value ? 8 : 10,
          itemWidth: isMobile.value ? 20 : 25,
          itemHeight: isMobile.value ? 10 : 14
        },
        yAxis: {
          ...baseOption.yAxis,
          min: 0,
          max: 100
        },
        series: [
          {
            name: 'K',
            type: 'line',
            data: props.data.k || [],
            smooth: true,
            lineStyle: { width: isMobile.value ? 1 : 1.5 },
            itemStyle: { color: '#2196F3' },
            showSymbol: !isMobile.value
          },
          {
            name: 'D',
            type: 'line',
            data: props.data.d || [],
            smooth: true,
            lineStyle: { width: isMobile.value ? 1 : 1.5 },
            itemStyle: { color: '#FF9800' },
            showSymbol: !isMobile.value
          },
          {
            name: 'J',
            type: 'line',
            data: props.data.j || [],
            smooth: true,
            lineStyle: { width: isMobile.value ? 1 : 1.5 },
            itemStyle: { color: '#9C27B0' },
            showSymbol: !isMobile.value
          }
        ]
      }

    case 'ma':
      return {
        ...baseOption,
        legend: {
          data: Object.keys(props.data.ma || {}),
          top: props.title ? '8%' : '5%',
          textStyle: {
            fontSize: isMobile.value ? 11 : 12
          },
          itemGap: isMobile.value ? 8 : 10,
          itemWidth: isMobile.value ? 20 : 25,
          itemHeight: isMobile.value ? 10 : 14
        },
        series: Object.entries(props.data.ma || {}).map(([name, data]: [string, any]) => ({
          name,
          type: 'line',
          data,
          smooth: true,
          lineStyle: { width: isMobile.value ? 1 : 1.5 },
          showSymbol: !isMobile.value
        }))
      }

    default:
      return baseOption
  }
}

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  chartInstance = echarts.init(chartRef.value)
  chartInstance.setOption(getChartOption())
  
  // 延迟resize确保容器尺寸正确
  setTimeout(() => {
    if (chartInstance) {
      chartInstance.resize()
    }
  }, 100)
}

// 更新图表
const updateChart = () => {
  if (chartInstance) {
    chartInstance.setOption(getChartOption())
    // 更新后也resize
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
watch(() => props.data, () => {
  updateChart()
}, { deep: true })

watch(isMobile, () => {
  updateChart()
})

// 监听标签页切换
watch(() => props.type, () => {
  setTimeout(() => {
    if (chartInstance) {
      chartInstance.resize()
    }
  }, 100)
})

onMounted(() => {
  initChart()
  window.addEventListener('resize', handleResize)
  
  // 使用MutationObserver监听容器尺寸变化
  if (chartRef.value) {
    const resizeObserver = new ResizeObserver(() => {
      if (chartInstance) {
        chartInstance.resize()
      }
    })
    resizeObserver.observe(chartRef.value)
    
    onUnmounted(() => {
      resizeObserver.disconnect()
    })
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
})
</script>

<style lang="scss" scoped>
.technical-chart {
  width: 100%;
  overflow: hidden;
  margin: 0;
  padding: 0;
  
  .chart-container {
    width: 100%;
    height: v-bind(height);
    min-height: 350px;
    margin: 0;
    padding: 0;
    
    // 移动端优化
    @media (max-width: 768px) {
      min-height: 320px;
      max-width: 100%;
    }
  }
}

// 移动端触摸优化
@media (max-width: 768px) {
  .technical-chart {
    // 启用硬件加速
    transform: translateZ(0);
    -webkit-transform: translateZ(0);
    
    // 优化触摸滚动
    -webkit-overflow-scrolling: touch;
    
    // 防止文字选择干扰触摸
    user-select: none;
    -webkit-user-select: none;
  }
}
</style>
