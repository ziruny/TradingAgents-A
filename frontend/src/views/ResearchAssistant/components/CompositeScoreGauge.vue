<template>
  <div class="gauge-wrapper">
    <v-chart :option="chartOption" :autoresize="true" style="height: 170px;" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { GaugeChart } from 'echarts/charts'
import { CanvasRenderer } from 'echarts/renderers'

use([GaugeChart, CanvasRenderer])

const props = defineProps<{ score: number }>()

const BUY = '#22C55E'
const HOLD = '#F59E0B'
const SELL = '#EF4444'

const chartOption = computed(() => ({
  series: [{
    type: 'gauge',
    startAngle: 210,
    endAngle: -30,
    center: ['50%', '58%'],
    radius: '90%',
    min: 0,
    max: 100,
    axisLine: {
      lineStyle: {
        width: 14,
        color: [
          [0.4, SELL],
          [0.6, HOLD],
          [0.8, '#84CC16'],
          [1, BUY],
        ],
      },
    },
    pointer: { length: '55%', width: 5, itemStyle: { color: 'auto' } },
    axisTick: { distance: -14, length: 5, lineStyle: { width: 1, color: '#999' } },
    splitLine: { distance: -14, length: 14, lineStyle: { width: 2, color: '#999' } },
    axisLabel: { distance: 20, color: '#94A3B8', fontSize: 9 },
    anchor: { show: true, size: 10 },
    title: { offsetCenter: [0, '82%'], color: '#94A3B8', fontSize: 11 },
    detail: {
      valueAnimation: true,
      formatter: '{value}',
      color: 'inherit',
      fontSize: 26,
      fontWeight: 'bold',
      fontFamily: 'IBM Plex Mono',
      offsetCenter: [0, '50%'],
    },
    data: [{ value: props.score, name: '综合评分' }],
  }],
}))
</script>

<style scoped>
.gauge-wrapper {
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
