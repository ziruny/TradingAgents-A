<template>
  <div class="radar-wrapper">
    <v-chart :option="chartOption" :autoresize="true" style="height: 280px;" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { RadarChart } from 'echarts/charts'
import { CanvasRenderer } from 'echarts/renderers'

use([RadarChart, CanvasRenderer])

const props = defineProps<{
  scores: { sentiment: number; fundamental: number; technical: number }
}>()

const INFO = '#3B82F6'
const BUY = '#22C55E'
const HOLD = '#F59E0B'

const chartOption = computed(() => ({
  radar: {
    center: ['50%', '55%'],
    radius: '70%',
    indicator: [
      { name: '舆情面', max: 100 },
      { name: '基本面', max: 100 },
      { name: '技术面', max: 100 },
    ],
    axisName: { color: '#94A3B8', fontSize: 12 },
    splitArea: {
      areaStyle: {
        color: ['rgba(255,255,255,0.02)', 'rgba(255,255,255,0.02)'],
      },
    },
  },
  series: [
    {
      type: 'radar',
      data: [
        {
          value: [props.scores.sentiment, props.scores.fundamental, props.scores.technical],
          name: '综合画像',
          areaStyle: { color: `rgba(59, 130, 246, 0.15)` },
          lineStyle: { color: INFO, width: 2 },
          itemStyle: { color: INFO },
          symbol: 'circle',
          symbolSize: 6,
        },
      ],
    },
  ],
}))
</script>

<style scoped>
.radar-wrapper {
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
