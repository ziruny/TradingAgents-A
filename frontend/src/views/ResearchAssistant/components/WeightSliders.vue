<template>
  <div class="weight-sliders">
    <!-- 一级：维度权重 -->
    <div class="sliders-header">
      <span class="sliders-title">维度权重</span>
      <el-button text size="small" type="primary" @click="handleReset">重置</el-button>
    </div>
    <div
      v-for="dim in dimensions"
      :key="dim.key"
      class="slider-row"
      :class="{ 'slider-row--parent': dim.key === 'technical' && hasTheoryScores }"
    >
      <!-- 技术面权重行：可点击展开/折叠子权重 -->
      <div
        class="slider-label"
        :class="{ 'slider-label--expandable': dim.key === 'technical' && hasTheoryScores }"
        @click="dim.key === 'technical' && hasTheoryScores && (theoryExpanded = !theoryExpanded)"
      >
        <span class="slider-label-text">
          <el-icon
            v-if="dim.key === 'technical' && hasTheoryScores"
            class="expand-arrow"
            :class="{ rotated: theoryExpanded }"
          >
            <ArrowRight />
          </el-icon>
          {{ dim.label }}
        </span>
        <span class="slider-value" :class="valueClass(localWeights[dim.key])"
          >{{ Math.round(localWeights[dim.key] * 100) }}%</span
        >
      </div>
      <el-slider
        :model-value="Math.round(localWeights[dim.key] * 100)"
        :min="0"
        :max="100"
        :step="1"
        :color="dim.color"
        @update:model-value="(v: number) => handleChange(dim.key, v)"
      />
    </div>

    <!-- 二级：理论子权重（折叠在技术面权重下） -->
    <el-collapse-transition>
      <div v-if="hasTheoryScores && theoryExpanded" class="theory-tree">
        <!-- 树形连接线 -->
        <div class="tree-branch">
          <div v-for="t in theoryItems" :key="t.key" class="tree-row">
            <div class="tree-lines">
              <span class="tree-vline" />
              <span class="tree-hline" />
            </div>
            <div class="tree-content">
              <div class="slider-label slider-label--theory">
                <span>{{ t.label }}</span>
                <div class="theory-meta">
                  <span
                    class="slider-value slider-value--theory"
                    :class="valueClass(localTheoryWeights[t.key])"
                  >
                    {{ Math.round(localTheoryWeights[t.key] * 100) }}%
                  </span>
                  <span class="theory-score">{{ theoryScores[t.key]?.toFixed(0) ?? '-' }}分</span>
                </div>
              </div>
              <el-slider
                :model-value="Math.round(localTheoryWeights[t.key] * 100)"
                :min="0"
                :max="100"
                :step="1"
                :color="t.color"
                @update:model-value="(v: number) => handleTheoryChange(t.key, v)"
              />
            </div>
          </div>
        </div>
        <div class="theory-reset-row">
          <el-button text size="small" type="primary" @click="handleTheoryReset"
            >重置子权重</el-button
          >
        </div>
      </div>
    </el-collapse-transition>

    <div class="hint-row">
      <p class="hint-text">拖动滑块调整权重，综合评分实时更新</p>
      <span v-if="saveStatusText" class="save-status" :class="`save-status--${saveStatus}`">
        {{ saveStatusText }}
      </span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, computed, ref, watch } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'

const props = defineProps<{
  weights: Record<string, number>
  defaultWeights: Record<string, number>
  theoryWeights: Record<string, number>
  defaultTheoryWeights: Record<string, number>
  theoryScores: Record<string, number>
  saveStatus?: 'idle' | 'saving' | 'saved' | 'error'
}>()

const emit = defineEmits<{
  'update:weights': [value: Record<string, number>]
  'update:theory-weights': [value: Record<string, number>]
}>()

const dimensions = [
  { key: 'fundamental', label: '基本面权重', color: '#22C55E' },
  { key: 'technical', label: '技术面权重', color: '#F59E0B' }
]

const theoryDefs = [
  { key: 'candlestick', label: 'K线形态', color: '#6366F1' },
  { key: 'pattern', label: '形态识别', color: '#8B5CF6' },
  { key: 'volume_price', label: '量价分析', color: '#EC4899' },
  { key: 'market_structure', label: '市场结构', color: '#F59E0B' },
  { key: 'fibonacci', label: '斐波那契', color: '#14B8A6' },
  { key: 'harmonic', label: '和谐交易', color: '#06B6D4' }
]

const localWeights = reactive<Record<string, number>>({ ...props.weights })
const localTheoryWeights = reactive<Record<string, number>>({ ...props.theoryWeights })
const theoryExpanded = ref(false)

const hasTheoryScores = computed(
  () =>
    Object.keys(props.theoryScores).length > 0 ||
    theoryDefs.some(t => props.theoryWeights[t.key] !== undefined)
)

const theoryItems = computed(() =>
  theoryDefs.filter(
    t => props.theoryWeights[t.key] !== undefined || props.defaultTheoryWeights[t.key] !== undefined
  )
)

const saveStatusText = computed(() => {
  if (props.saveStatus === 'saving') return '正在为当前账号保存'
  if (props.saveStatus === 'saved') return '已为当前账号自动保存'
  if (props.saveStatus === 'error') return '自动保存失败'
  return ''
})

watch(
  () => props.weights,
  w => {
    Object.assign(localWeights, w)
  },
  { deep: true }
)

watch(
  () => props.theoryWeights,
  w => {
    Object.assign(localTheoryWeights, w)
  },
  { deep: true }
)

function handleChange(changedKey: string, newPercent: number) {
  const newVal = newPercent / 100
  const oldVal = localWeights[changedKey]
  const delta = newVal - oldVal

  const others = dimensions.filter(d => d.key !== changedKey)
  const othersTotal = others.reduce((s, d) => s + localWeights[d.key], 0)

  localWeights[changedKey] = newVal

  if (othersTotal > 0) {
    for (const d of others) {
      const share = localWeights[d.key] / othersTotal
      localWeights[d.key] = Math.max(0, localWeights[d.key] - delta * share)
    }
  } else {
    const split = -delta / others.length
    for (const d of others) {
      localWeights[d.key] = Math.max(0, split)
    }
  }

  emit('update:weights', { ...localWeights })
}

function handleReset() {
  Object.assign(localWeights, props.defaultWeights)
  emit('update:weights', { ...localWeights })
}

function handleTheoryChange(changedKey: string, newPercent: number) {
  const newVal = newPercent / 100
  const oldVal = localTheoryWeights[changedKey]
  const delta = newVal - oldVal

  const items = theoryItems.value
  const others = items.filter(t => t.key !== changedKey)
  const othersTotal = others.reduce((s, t) => s + (localTheoryWeights[t.key] ?? 0), 0)

  localTheoryWeights[changedKey] = newVal

  if (othersTotal > 0) {
    for (const t of others) {
      const share = (localTheoryWeights[t.key] ?? 0) / othersTotal
      localTheoryWeights[t.key] = Math.max(0, (localTheoryWeights[t.key] ?? 0) - delta * share)
    }
  } else {
    const split = -delta / others.length
    for (const t of others) {
      localTheoryWeights[t.key] = Math.max(0, split)
    }
  }

  emit('update:theory-weights', { ...localTheoryWeights })
}

function handleTheoryReset() {
  Object.assign(localTheoryWeights, props.defaultTheoryWeights)
  emit('update:theory-weights', { ...localTheoryWeights })
}

function valueClass(val: number): string {
  if (val >= 0.4) return 'val-high'
  if (val >= 0.2) return 'val-mid'
  return 'val-low'
}
</script>

<style scoped>
.weight-sliders {
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 16px;
  max-height: min(68vh, 620px);
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
  scrollbar-color: rgba(96, 165, 250, 0.55) transparent;
}
.weight-sliders::-webkit-scrollbar {
  width: 8px;
}
.weight-sliders::-webkit-scrollbar-thumb {
  background: rgba(96, 165, 250, 0.55);
  border-radius: 999px;
}
.weight-sliders::-webkit-scrollbar-track {
  background: transparent;
}
.sliders-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.sliders-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}
.slider-row {
  margin-bottom: 10px;
}
.slider-row--parent {
  margin-bottom: 4px;
}
.slider-label {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 4px;
}
.slider-label--expandable {
  cursor: pointer;
  user-select: none;
  &:hover {
    color: var(--text-primary);
  }
}
.slider-label-text {
  display: flex;
  align-items: center;
  gap: 2px;
}
.expand-arrow {
  font-size: 12px;
  transition: transform 0.2s;
  &.rotated {
    transform: rotate(90deg);
  }
}
.slider-label--theory {
  font-size: 11px;
  margin-bottom: 4px;
}
.slider-value {
  font-family: 'IBM Plex Mono', monospace;
  font-weight: 600;
  font-size: 13px;
}
.slider-value--theory {
  font-size: 11px;
}
.theory-meta {
  display: flex;
  align-items: center;
  gap: 6px;
}
.theory-score {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 10px;
  color: var(--text-tertiary);
  min-width: 28px;
  text-align: right;
}
.val-high {
  color: var(--color-buy);
}
.val-mid {
  color: var(--color-hold);
}
.val-low {
  color: var(--color-sell);
}

/* 树形阶梯 */
.theory-tree {
  margin-top: 2px;
  margin-bottom: 4px;
}
.tree-row {
  display: flex;
  gap: 0;
}
.tree-lines {
  width: 20px;
  flex-shrink: 0;
  position: relative;
}
.tree-vline {
  position: absolute;
  left: 4px;
  top: 0;
  bottom: 0;
  width: 1px;
  background: var(--border-color);
}
.tree-hline {
  position: absolute;
  left: 4px;
  top: 12px;
  width: 10px;
  height: 1px;
  background: var(--border-color);
}
.tree-row:last-child .tree-vline {
  bottom: 50%;
}
.tree-content {
  flex: 1;
  min-width: 0;
  padding-bottom: 6px;
}
.theory-reset-row {
  padding-left: 20px;
  margin-top: -2px;
}

.hint-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 8px;
}
.hint-text {
  font-size: 11px;
  color: var(--text-tertiary);
  margin: 0;
}
.save-status {
  font-size: 11px;
  white-space: nowrap;
  transition: color 0.2s ease;
}
.save-status--saving {
  color: var(--text-secondary);
}
.save-status--saved {
  color: var(--color-buy);
}
.save-status--error {
  color: var(--color-sell);
}
</style>
