<template>
  <div class="profile-panel ta-section">
    <!-- Loading skeleton -->
    <template v-if="loading">
      <el-card class="ta-card" shadow="hover">
        <div class="skeleton-grid">
          <el-skeleton v-for="i in 2" :key="i" animated>
            <template #template>
              <div class="skel-card">
                <el-skeleton-item variant="text" /><el-skeleton-item
                  variant="text"
                  style="width: 60%"
                />
              </div>
            </template>
          </el-skeleton>
        </div>
        <el-skeleton animated style="margin-top: 16px">
          <template #template>
            <el-skeleton-item variant="rect" style="height: 220px" />
          </template>
        </el-skeleton>
      </el-card>
    </template>

    <!-- Error state -->
    <el-alert
      v-else-if="error"
      :title="error"
      type="error"
      show-icon
      closable
      @close="error = ''"
    />

    <!-- Content -->
    <template v-else-if="profile">
      <el-card class="profile-card ta-card" shadow="hover">
        <!-- Stock summary header -->
        <div v-if="profile.fundamental" class="summary-hero">
          <div class="summary-hero__main">
            <div class="summary-heading">
              <div class="summary-title-group">
                <h3 class="summary-title">
                  {{ profile.stock_name || profile.fundamental.stock_name }}
                </h3>
                <span class="summary-code">{{ profile.stock_code }}</span>
              </div>
              <div class="summary-actions">
                <el-button text type="primary" size="small" @click="weightDialogVisible = true">
                  分析权重 <el-icon><Setting /></el-icon>
                </el-button>
              </div>
            </div>

            <div class="summary-meta">
              <span class="meta-pill">{{ profile.fundamental.industry || '-' }}</span>
              <span class="meta-pill meta-pill--soft">{{ profile.fundamental.market || '-' }}</span>
              <span class="meta-status">
                <span class="meta-status__label">综合推荐</span>
                <span
                  class="kpi-badge"
                  :class="
                    recommendClass(profile.composite.recommendation || recalculatedRecommendation)
                  "
                >
                  {{ profile.composite.recommendation || recalculatedRecommendation }}
                </span>
              </span>
              <span class="meta-status">
                <span class="meta-status__label">行业热度</span>
                <span class="meta-status__value">
                  {{ profile.composite.sentiment_score.toFixed(0) }}
                  <span class="sentiment-tag" :class="'sentiment--' + sentimentType">{{
                    sentimentLabel
                  }}</span>
                </span>
              </span>
            </div>

            <div class="summary-metrics">
              <div class="metric-card metric-card--featured">
                <span class="metric-label">总市值</span>
                <span class="metric-value">{{ fmtMv(profile.fundamental.total_mv) }}</span>
              </div>
              <div class="metric-card metric-card--featured">
                <span class="metric-label">流通市值</span>
                <span class="metric-value">{{ fmtMv(profile.fundamental.circ_mv) }}</span>
              </div>
              <div class="metric-card">
                <span class="metric-label">PE</span>
                <span class="metric-value">{{
                  fmtVal(profile.fundamental.pe_ttm ?? profile.fundamental.pe)
                }}</span>
              </div>
              <div class="metric-card">
                <span class="metric-label">PB</span>
                <span class="metric-value">{{ fmtVal(profile.fundamental.pb) }}</span>
              </div>
              <div class="metric-card">
                <span class="metric-label">现价</span>
                <span class="metric-value">{{ fmtVal(profile.fundamental.current_price) }}</span>
              </div>
              <div class="metric-card">
                <span class="metric-label">
                  每日涨跌幅
                  <span v-if="fundamentalDateLabel" class="metric-date">{{
                    fundamentalDateLabel
                  }}</span>
                </span>
                <span class="metric-value" :class="changeClass(profile.fundamental.change_percent)">
                  {{ fmtPercent(profile.fundamental.change_percent) }}
                </span>
              </div>
            </div>
          </div>

          <div class="overview-card gauge-card">
            <div class="chart-label-row">
              <div class="label-left">
                <h4 class="chart-label">综合评分</h4>
                <el-tooltip :content="methodologyTooltip" placement="bottom" raw-content>
                  <el-icon class="method-icon" :size="14"><QuestionFilled /></el-icon>
                </el-tooltip>
              </div>
            </div>
            <CompositeScoreGauge :score="displayScore" />
          </div>
        </div>

        <!-- K-line: left chart + right conclusions -->
        <div v-if="klineData.length > 0" class="kline-section">
          <div class="kline-chart">
            <div class="kline-header">
              <h4 class="section-title">K线图</h4>
              <div class="adj-toggle">
                <el-radio-group
                  :model-value="props.adjType"
                  size="small"
                  @change="(v: any) => emit('update:adj-type', v)"
                >
                  <el-radio-button value="qfq">前复权</el-radio-button>
                  <el-radio-button value="none">不复权</el-radio-button>
                  <el-radio-button value="hfq">后复权</el-radio-button>
                </el-radio-group>
              </div>
            </div>
            <TechnicalAnalysisChart
              :kline-data="klineData"
              :dates="klineDates"
              :volume-data="volumeData"
              :signals="[]"
              :key-levels="{}"
              height="420px"
              :show-filters="false"
            />
          </div>
          <div class="kline-conclusions">
            <h4 class="section-title">技术分析结论</h4>
            <div class="conclusions-content">
              <!-- Theory scores -->
              <div class="conc-section">
                <div class="conc-label">理论得分</div>
                <div class="theory-scores-list">
                  <div v-for="entry in theoryEntries" :key="entry.key" class="theory-score-row">
                    <span class="theory-name">{{ entry.label }}</span>
                    <span class="theory-score" :class="scoreClass(entry.value)">{{
                      entry.value.toFixed(0)
                    }}</span>
                    <el-progress
                      :percentage="entry.value"
                      :color="
                        entry.value >= 80 ? '#22C55E' : entry.value >= 60 ? '#F59E0B' : '#EF4444'
                      "
                      :stroke-width="4"
                      :show-text="false"
                      style="flex: 1; min-width: 40px"
                    />
                  </div>
                </div>
              </div>
              <!-- Top signals -->
              <div v-if="topSignals.length > 0" class="conc-section">
                <div class="conc-label">关键信号</div>
                <div class="signals-list">
                  <div
                    v-for="(s, i) in topSignals"
                    :key="i"
                    class="signal-row"
                    :class="'signal--' + s.type"
                  >
                    <span class="signal-desc">{{ s.description }}</span>
                    <span class="signal-strength">{{ s.strength.toFixed(0) }}</span>
                  </div>
                </div>
              </div>
              <!-- Key levels -->
              <div v-if="hasKeyLevels" class="conc-section">
                <div class="conc-label">关键价位</div>
                <div class="levels-list">
                  <div v-if="resistanceLevels.length > 0" class="level-group">
                    <span class="level-type resistance">阻力</span>
                    <span v-for="(l, i) in resistanceLevels" :key="i" class="level-value">{{
                      l.toFixed(2)
                    }}</span>
                  </div>
                  <div v-if="supportLevels.length > 0" class="level-group">
                    <span class="level-type support">支撑</span>
                    <span v-for="(l, i) in supportLevels" :key="i" class="level-value">{{
                      l.toFixed(2)
                    }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </el-card>

      <!-- 权重调整弹窗 -->
      <el-dialog
        v-model="weightDialogVisible"
        title="分析权重调整"
        width="480px"
        class="weight-dialog"
        :close-on-click-modal="true"
        destroy-on-close
      >
        <WeightSliders
          :weights="weights"
          :default-weights="defaultWeights"
          :theory-weights="theoryWeights"
          :default-theory-weights="defaultTheoryWeights"
          :theory-scores="theoryScores"
          :save-status="saveStatus"
          @update:weights="$emit('update:weights', $event)"
          @update:theory-weights="$emit('update:theory-weights', $event)"
        />
      </el-dialog>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { Setting, QuestionFilled } from '@element-plus/icons-vue'
import type { UnifiedStockProfile } from '@/types/engine'
import CompositeScoreGauge from './CompositeScoreGauge.vue'
import WeightSliders from './WeightSliders.vue'
import TechnicalAnalysisChart from '@/components/charts/TechnicalAnalysisChart.vue'

const props = defineProps<{
  profile: UnifiedStockProfile | null
  loading: boolean
  weights: Record<string, number>
  defaultWeights: Record<string, number>
  theoryWeights: Record<string, number>
  defaultTheoryWeights: Record<string, number>
  theoryScores: Record<string, number>
  saveStatus?: 'idle' | 'saving' | 'saved' | 'error'
  displayScore: number
  recalculatedRecommendation: string
  dimensionScores: { sentiment: number; fundamental: number; technical: number }
  klineData: any[][]
  klineDates: string[]
  volumeData: number[]
  adjType: 'none' | 'qfq' | 'hfq'
}>()

const emit = defineEmits<{
  'update:weights': [value: Record<string, number>]
  'update:theory-weights': [value: Record<string, number>]
  'update:adj-type': [value: 'none' | 'qfq' | 'hfq']
}>()

const error = ref('')
const weightDialogVisible = ref(false)

const methodologyTooltip = computed(() => {
  const fd = props.profile?.fundamental
  if (!fd) return '基本面评分'
  if (fd.scoring_method === 'piotroski') {
    const p = fd.fscore_computable ?? 0
    const t = fd.fscore_total ?? 0
    const details = (fd.fscore_criteria || [])
      .filter(c => c.computable)
      .map(c => `${c.passed ? '✓' : '✗'} ${c.name}`)
      .join('<br>')
    const skipped = (fd.fscore_criteria || []).filter(c => !c.computable).map(c => `⊘ ${c.name}`)
    return `Piotroski F-Score<br>${t.toFixed(0)}分 · ${p}项可计算${details ? '<br><br>' + details : ''}${skipped.length > 0 ? '<br><br>数据不足：<br>' + skipped.join('<br>') : ''}`
  }
  if (fd.scoring_method === 'valuation_percentile') {
    const details = (fd.fscore_criteria || [])
      .filter(c => c.computable)
      .map(c => {
        const pct = c.value != null ? ` (${c.value}分位)` : ''
        return `${c.passed ? '✓' : '✗'} ${c.name}${pct}`
      })
      .join('<br>')
    return `PE/PB 行业分位法${details ? '<br><br>' + details : ''}`
  }
  return '简单启发式 (涨跌幅 + PE)'
})

function fmtMv(mv: number | null | undefined): string {
  if (mv == null) return '-'
  if (mv >= 10000) return (mv / 10000).toFixed(2) + '亿'
  return mv.toFixed(0) + '万'
}
function fmtVal(v: number | null | undefined): string {
  if (v == null) return '-'
  return v.toFixed(2)
}
function fmtPercent(v: number | null | undefined): string {
  if (v == null) return '-'
  const sign = v > 0 ? '+' : ''
  return `${sign}${v.toFixed(2)}%`
}

const fundamentalDateLabel = computed(() => {
  const raw = props.profile?.fundamental?.data_date
  if (!raw) return ''
  const match = raw.match(/\d{4}-\d{2}-\d{2}/)
  return match ? match[0] : raw.slice(0, 10)
})

const sentimentType = computed(() => {
  const s = props.profile?.sentiment?.sentiment
  if (s === 'positive' || s === 'negative') return s
  return 'neutral'
})
const sentimentLabel = computed(() => {
  if (sentimentType.value === 'positive') return '积极'
  if (sentimentType.value === 'negative') return '消极'
  return '中性'
})
function recommendClass(rec: string): string {
  if (!rec) return 'badge-neutral'
  if (rec.includes('强烈') || rec.includes('推荐')) return 'badge-buy'
  if (rec === '推荐') return 'badge-buy'
  if (rec === '关注') return 'badge-info'
  if (rec === '观望') return 'badge-hold'
  return 'badge-sell'
}

const THEORY_LABELS: Record<string, string> = {
  trend_following: '趋势跟踪',
  mean_reversion: '均值回归',
  candlestick: 'K线形态',
  pattern: '图形形态',
  volume_price: '量价分析',
  market_structure: '市场结构',
  fibonacci: '斐波那契',
  harmonic: '谐波形态',
  support_resistance: '支撑阻力',
  breakout: '突破信号'
}

const theoryEntries = computed(() => {
  const ts = props.profile?.technical?.theory_scores
  if (!ts) return []
  return Object.entries(ts)
    .map(([k, v]) => ({ key: k, label: THEORY_LABELS[k] || k, value: v }))
    .sort((a, b) => b.value - a.value)
})

const topSignals = computed(() => {
  const signals = props.profile?.technical?.top_signals ?? []
  return [...signals].sort((a, b) => b.strength - a.strength).slice(0, 8)
})

const hasKeyLevels = computed(() => {
  const kl = props.profile?.technical?.key_levels
  return kl && (kl.support?.length > 0 || kl.resistance?.length > 0)
})

const supportLevels = computed(() => {
  return (props.profile?.technical?.key_levels?.support ?? []).slice(0, 3)
})

const resistanceLevels = computed(() => {
  return (props.profile?.technical?.key_levels?.resistance ?? []).slice(0, 3)
})

function scoreClass(v: number): string {
  if (v >= 80) return 'sc-buy'
  if (v >= 60) return 'sc-hold'
  return 'sc-sell'
}
function changeClass(v: number | null | undefined): string {
  if (v == null) return 'change-flat'
  if (v > 0) return 'change-up'
  if (v < 0) return 'change-down'
  return 'change-flat'
}
</script>

<style scoped>
.profile-panel {
  animation: fadeInUp 0.35s ease-out;
}
@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(12px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.profile-card :deep(.el-card__body) {
  padding: 20px;
}

.summary-hero {
  display: grid;
  grid-template-columns: minmax(0, 1.7fr) minmax(280px, 0.9fr);
  gap: 16px;
  margin-bottom: 16px;
}
.summary-hero__main {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.08), rgba(15, 23, 42, 0.04));
  border: 1px solid var(--border-color);
  border-radius: 16px;
  padding: 16px;
}
.summary-heading {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}
.summary-title-group {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 10px;
}
.summary-title {
  margin: 0;
  font-size: 24px;
  line-height: 1.1;
  font-weight: 700;
  color: var(--text-primary);
}
.summary-code {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 15px;
  color: var(--text-secondary);
}
.summary-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}
.summary-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 10px;
  align-items: center;
}
.meta-pill {
  display: inline-flex;
  align-items: center;
  padding: 5px 11px;
  border-radius: 999px;
  background: rgba(59, 130, 246, 0.12);
  color: var(--color-info);
  font-size: 12px;
  font-weight: 600;
}
.meta-pill--soft {
  background: var(--bg-tertiary);
  color: var(--text-secondary);
}
.meta-status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 32px;
}
.meta-status__label {
  font-size: 11px;
  color: var(--text-secondary);
}
.meta-status__value {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-family: 'IBM Plex Mono', monospace;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}
.summary-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}
.metric-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-height: 76px;
  padding: 12px 14px;
  border-radius: 14px;
  background: rgba(15, 23, 42, 0.24);
  border: 1px solid var(--border-color);
}
.metric-card--featured {
  background: rgba(59, 130, 246, 0.08);
}
.metric-label {
  display: flex;
  align-items: baseline;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 11px;
  color: var(--text-secondary);
}
.metric-date {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 10px;
  color: var(--text-tertiary);
}
.metric-value {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 22px;
  line-height: 1.1;
  font-weight: 700;
  color: var(--text-primary);
}

.skeleton-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
}
.skel-card {
  padding: 12px;
  background: var(--bg-secondary);
  border-radius: 8px;
}

.overview-card {
  min-width: 0;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 16px;
  padding: 16px;
  transition: border-color 0.2s;
}
.overview-card:hover {
  border-color: var(--border-color-strong);
}
.gauge-card {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: stretch;
  min-height: 100%;
}
.gauge-card :deep(.gauge-wrapper) {
  width: 100%;
}
.kpi-badge {
  font-size: 14px;
  font-weight: 600;
  padding: 5px 12px;
  border-radius: 999px;
  display: inline-block;
}
.badge-buy {
  background: var(--color-buy-bg);
  color: var(--color-buy);
}
.badge-hold {
  background: var(--color-hold-bg);
  color: var(--color-hold);
}
.badge-sell {
  background: var(--color-sell-bg);
  color: var(--color-sell);
}
.badge-info {
  background: rgba(59, 130, 246, 0.12);
  color: var(--color-info);
}
.badge-neutral {
  background: var(--bg-tertiary);
  color: var(--text-secondary);
}
.sentiment-tag {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
}
.sentiment--positive {
  background: var(--color-buy-bg);
  color: var(--color-buy);
}
.sentiment--negative {
  background: var(--color-sell-bg);
  color: var(--color-sell);
}
.sentiment--neutral {
  background: var(--bg-tertiary);
  color: var(--text-secondary);
}
.chart-label-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  margin-bottom: 8px;
}
.label-left {
  display: flex;
  align-items: center;
  gap: 5px;
}
.chart-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  margin: 0;
}
.method-icon {
  color: var(--text-tertiary);
  cursor: help;
}
.method-icon:hover {
  color: var(--color-info);
}

/* K-line split layout */
.kline-section {
  display: grid;
  grid-template-columns: minmax(0, 1.7fr) minmax(280px, 0.9fr);
  gap: 16px;
  margin-top: 16px;
  align-items: start;
}
.kline-chart {
  min-width: 0;
}
.kline-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.kline-header .section-title {
  margin: 0;
}
.adj-toggle .el-radio-group {
  gap: 0;
}
.kline-conclusions {
  min-width: 240px;
  width: 100%;
  max-width: none;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 14px;
  overflow-y: auto;
  max-height: 488px;
}
.section-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  margin: 0 0 10px;
}
.conclusions-content {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.conc-section {
  /* each sub-section */
}
.conc-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 6px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

/* Theory scores list */
.theory-scores-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.theory-score-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}
.theory-name {
  width: 56px;
  flex-shrink: 0;
  color: var(--text-secondary);
}
.theory-score {
  width: 28px;
  text-align: right;
  font-family: 'IBM Plex Mono', monospace;
  font-weight: 600;
  font-size: 12px;
  flex-shrink: 0;
}
.sc-buy {
  color: var(--color-buy);
}
.sc-hold {
  color: var(--color-hold);
}
.sc-sell {
  color: var(--color-sell);
}

/* Signals list */
.signals-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.signal-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  font-size: 12px;
  background: var(--bg-tertiary);
}
.signal--buy {
  border-left: 3px solid var(--color-buy);
}
.signal--sell {
  border-left: 3px solid var(--color-sell);
}
.signal--neutral {
  border-left: 3px solid var(--color-info);
}
.signal-desc {
  flex: 1;
  color: var(--text-primary);
  line-height: 1.5;
  white-space: normal;
  word-break: break-word;
}
.signal-strength {
  font-family: 'IBM Plex Mono', monospace;
  font-weight: 600;
  color: var(--text-secondary);
  flex-shrink: 0;
  min-width: 28px;
  text-align: right;
  padding-top: 1px;
}

/* Key levels */
.levels-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.level-group {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}
.level-type {
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 11px;
  flex-shrink: 0;
}
.level-type.resistance {
  background: var(--color-sell-bg);
  color: var(--color-sell);
}
.level-type.support {
  background: var(--color-buy-bg);
  color: var(--color-buy);
}
.level-value {
  font-family: 'IBM Plex Mono', monospace;
  color: var(--text-primary);
}
.change-up {
  color: var(--color-buy);
}
.change-down {
  color: var(--color-sell);
}
.change-flat {
  color: var(--text-primary);
}

.weight-dialog :deep(.el-dialog) {
  max-height: 80vh;
  display: flex;
  flex-direction: column;
}

.weight-dialog :deep(.el-dialog__body) {
  overflow-y: auto;
  max-height: calc(80vh - 120px);
  padding-right: 12px;
}

@media (max-width: 767px) {
  .profile-card :deep(.el-card__body) {
    padding: 12px;
  }
  .skeleton-grid {
    grid-template-columns: 1fr;
  }
  .summary-hero {
    grid-template-columns: 1fr;
  }
  .summary-hero__main {
    padding: 14px;
  }
  .summary-heading {
    flex-direction: column;
  }
  .summary-title {
    font-size: 22px;
  }
  .summary-actions {
    width: 100%;
    justify-content: space-between;
  }
  .summary-metrics {
    grid-template-columns: 1fr;
  }
  .metric-card {
    min-height: auto;
  }
  .kline-section {
    grid-template-columns: 1fr;
  }
  .kline-conclusions {
    max-height: none;
  }
  .weight-dialog :deep(.el-dialog) {
    width: min(480px, calc(100vw - 24px)) !important;
    max-height: 85vh;
  }
  .weight-dialog :deep(.el-dialog__body) {
    max-height: calc(85vh - 112px);
    padding-right: 8px;
  }
}

@media (max-width: 1100px) {
  .summary-hero {
    grid-template-columns: 1fr;
  }
  .kline-section {
    grid-template-columns: 1fr;
  }
  .summary-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
