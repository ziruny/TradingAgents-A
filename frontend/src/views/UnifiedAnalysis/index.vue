<template>
  <div class="unified-analysis ta-page">
    <!-- 页面头部 -->
    <div class="page-header ta-page-header ta-page-header--sticky">
      <div class="header-content ta-page-header__left">
        <div class="title-section">
          <h1 class="page-title ta-page-title">
            <el-icon class="title-icon"><TrendCharts /></el-icon>
            智能研判
          </h1>
          <p class="page-description ta-page-subtitle">
            AI 驱动的舆情、基本面、技术面三维研判
          </p>
        </div>
      </div>
    </div>

    <!-- 搜索区域 -->
    <div class="search-section ta-section">
      <el-card class="search-card ta-card" shadow="hover">
        <div class="search-row">
          <el-input
            v-model="stockCode"
            placeholder="输入6位股票代码，如 000001"
            size="large"
            clearable
            @keyup.enter="handleScan"
            class="search-input"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
          <el-button
            type="primary"
            size="large"
            @click="handleScan"
            :loading="scanning"
            :disabled="!stockCode.trim()"
            class="scan-btn ta-touch-btn"
          >
            <el-icon><TrendCharts /></el-icon>
            快速扫描
          </el-button>
        </div>
      </el-card>
    </div>

    <!-- 扫描结果 -->
    <div v-if="profile" class="result-section ta-section">
      <!-- 股票概览 -->
      <el-card class="overview-card ta-card" shadow="hover">
        <div class="stock-overview">
          <div class="stock-info">
            <h2 class="stock-name">
              {{ profile.stock_name || profile.stock_code }}
              <span class="stock-code">{{ profile.stock_code }}</span>
            </h2>
            <div class="stock-meta">
              <el-tag v-if="profile.industry" size="small">{{ profile.industry }}</el-tag>
              <span v-if="profile.fundamental?.current_price" class="price">
                ¥{{ profile.fundamental.current_price.toFixed(2) }}
              </span>
              <span
                v-if="profile.fundamental?.change_percent != null"
                class="change"
                :class="profile.fundamental.change_percent >= 0 ? 'up' : 'down'"
              >
                {{ profile.fundamental.change_percent >= 0 ? '+' : '' }}{{ profile.fundamental.change_percent.toFixed(2) }}%
              </span>
            </div>
          </div>
          <div class="composite-score">
            <div class="score-circle" :class="getScoreClass(profile.composite.overall)">
              <span class="score-value">{{ profile.composite.overall.toFixed(1) }}</span>
              <span class="score-label">综合评分</span>
            </div>
            <el-tag :type="getRecommendationType(profile.composite.recommendation)" size="large">
              {{ profile.composite.recommendation }}
            </el-tag>
          </div>
        </div>
      </el-card>

      <!-- 三维卡片 -->
      <el-row :gutter="20" class="dimension-cards">
        <!-- 舆情维度 -->
        <el-col :xs="24" :sm="8">
          <el-card class="dimension-card sentiment-card ta-card" shadow="hover">
            <template #header>
              <div class="card-header">
                <el-icon><ChatDotRound /></el-icon>
                <span>舆情面</span>
                <el-tag v-if="profile.sentiment" size="small" type="info">行业级</el-tag>
              </div>
            </template>
            <div v-if="profile.sentiment" class="dimension-content">
              <div class="dim-score">
                <span class="score" :class="getScoreClass(profile.sentiment.score)">
                  {{ profile.sentiment.score.toFixed(1) }}
                </span>
              </div>
              <div class="dim-details">
                <div class="detail-item">
                  <span class="label">情绪</span>
                  <el-tag :type="getSentimentType(profile.sentiment.sentiment)" size="small">
                    {{ getSentimentText(profile.sentiment.sentiment) }}
                  </el-tag>
                </div>
                <div class="detail-item">
                  <span class="label">事件数</span>
                  <span class="value">{{ profile.sentiment.event_count }}</span>
                </div>
                <div class="detail-item">
                  <span class="label">AI行业</span>
                  <span class="value">{{ profile.sentiment.ai_industry || '-' }}</span>
                </div>
                <div class="detail-item">
                  <span class="label">匹配行业</span>
                  <span class="value">{{ profile.sentiment.matched_industry || '-' }}</span>
                </div>
                <div class="detail-item">
                  <span class="label">置信度</span>
                  <el-progress
                    :percentage="Math.round(profile.sentiment.confidence * 100)"
                    :stroke-width="6"
                    :show-text="false"
                    style="width: 80px"
                  />
                  <span class="value">{{ (profile.sentiment.confidence * 100).toFixed(0) }}%</span>
                </div>
              </div>
              <div v-if="profile.sentiment.keywords.length" class="dim-keywords">
                <el-tag v-for="kw in profile.sentiment.keywords.slice(0, 3)" :key="kw" size="small" type="info" class="keyword-tag">
                  {{ kw }}
                </el-tag>
              </div>
            </div>
            <el-empty v-else description="暂无舆情数据" :image-size="60" />
          </el-card>
        </el-col>

        <!-- 基本面维度 -->
        <el-col :xs="24" :sm="8">
          <el-card class="dimension-card fundamental-card ta-card" shadow="hover">
            <template #header>
              <div class="card-header">
                <el-icon><DataAnalysis /></el-icon>
                <span>基本面</span>
              </div>
            </template>
            <div v-if="profile.fundamental" class="dimension-content">
              <div class="dim-score">
                <span class="score" :class="getScoreClass(fundamentalScore)">
                  {{ fundamentalScore.toFixed(1) }}
                </span>
              </div>
              <div class="dim-details">
                <div class="detail-item">
                  <span class="label">总市值</span>
                  <span class="value">{{ formatMarketCap(profile.fundamental.total_mv) }}</span>
                </div>
                <div class="detail-item">
                  <span class="label">流通市值</span>
                  <span class="value">{{ formatMarketCap(profile.fundamental.circ_mv) }}</span>
                </div>
                <div class="detail-item" v-if="profile.fundamental.pe_ttm != null">
                  <span class="label">PE(TTM)</span>
                  <span class="value">{{ profile.fundamental.pe_ttm.toFixed(1) }}</span>
                </div>
                <div class="detail-item" v-else-if="profile.fundamental.pe != null">
                  <span class="label">PE</span>
                  <span class="value">{{ profile.fundamental.pe.toFixed(1) }}</span>
                </div>
                <div class="detail-item" v-if="profile.fundamental.pb != null">
                  <span class="label">PB</span>
                  <span class="value">{{ profile.fundamental.pb.toFixed(2) }}</span>
                </div>
                <div class="detail-item" v-if="profile.fundamental.turnover_rate != null">
                  <span class="label">换手率</span>
                  <span class="value">{{ profile.fundamental.turnover_rate.toFixed(2) }}%</span>
                </div>
              </div>
            </div>
            <el-empty v-else description="暂无基本面数据" :image-size="60" />
          </el-card>
        </el-col>

        <!-- 技术面维度 -->
        <el-col :xs="24" :sm="8">
          <el-card class="dimension-card technical-card ta-card" shadow="hover">
            <template #header>
              <div class="card-header">
                <el-icon><Histogram /></el-icon>
                <span>技术面</span>
              </div>
            </template>
            <div v-if="profile.technical" class="dimension-content">
              <div class="dim-score">
                <span class="score" :class="getScoreClass(profile.technical.composite_score)">
                  {{ profile.technical.composite_score.toFixed(1) }}
                </span>
              </div>
              <div class="dim-details">
                <div
                  v-for="(score, theory) in profile.technical.theory_scores"
                  :key="theory"
                  class="detail-item theory-item"
                >
                  <span class="label">{{ getTheoryName(theory) }}</span>
                  <el-progress
                    :percentage="Math.round(score)"
                    :stroke-width="8"
                    :color="getProgressColor(score)"
                    style="width: 100px"
                  />
                  <span class="value">{{ score.toFixed(0) }}</span>
                </div>
              </div>
              <div v-if="profile.technical.summary" class="dim-summary">
                {{ profile.technical.summary }}
              </div>
            </div>
            <el-empty v-else description="暂无技术分析数据" :image-size="60" />
          </el-card>
        </el-col>
      </el-row>

      <!-- 数据新鲜度 -->
      <div class="freshness-info" v-if="profile.data_freshness">
        <el-icon><Clock /></el-icon>
        <span>{{ profile.data_freshness }}</span>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-else-if="!scanning" class="empty-section ta-section">
      <el-card class="empty-card ta-card" shadow="hover">
        <el-empty description="输入股票代码开始三维分析">
          <template #image>
            <el-icon :size="80" color="#c0c4cc"><TrendCharts /></el-icon>
          </template>
        </el-empty>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { quickScan } from '@/api/engine'
import type { UnifiedStockProfile } from '@/types/engine'

const stockCode = ref('')
const scanning = ref(false)
const profile = ref<UnifiedStockProfile | null>(null)

const fundamentalScore = computed(() => {
  if (!profile.value?.fundamental) return 0
  const f = profile.value.fundamental
  let score = 60
  const chg = f.change_percent || 0
  score += Math.max(-20, Math.min(20, chg * 2))
  const pe = f.pe_ttm ?? f.pe
  if (pe != null && pe > 0) {
    if (pe < 15) score += 5
    else if (pe < 30) score += 0
    else if (pe < 60) score -= 5
    else score -= 10
  }
  return Math.max(0, Math.min(100, score))
})

const handleScan = async () => {
  const code = stockCode.value.trim()
  if (!code || code.length !== 6 || !/^\d{6}$/.test(code)) {
    ElMessage.warning('请输入6位数字股票代码')
    return
  }
  scanning.value = true
  profile.value = null
  try {
    const res = await quickScan(code)
    profile.value = ((res as any)?.data || res) as UnifiedStockProfile
  } catch (e: any) {
    ElMessage.error(e?.message || '扫描失败')
  } finally {
    scanning.value = false
  }
}

const getScoreClass = (score: number) => {
  if (score >= 80) return 'score-high'
  if (score >= 60) return 'score-medium'
  return 'score-low'
}

const getRecommendationType = (rec: string) => {
  if (rec.includes('推荐')) return 'success'
  if (rec.includes('关注')) return 'warning'
  if (rec.includes('观望')) return 'info'
  return 'danger'
}

const getSentimentType = (s: string) => {
  if (s === 'positive') return 'success'
  if (s === 'negative') return 'danger'
  return 'info'
}

const getSentimentText = (s: string) => {
  if (s === 'positive') return '正面'
  if (s === 'negative') return '负面'
  return '中性'
}

const getTheoryName = (id: string) => {
  const map: Record<string, string> = {
    candlestick: '蜡烛图',
    pattern: '经典形态',
    volume_price: '量价分析',
    market_structure: '市场结构',
    fibonacci: '斐波那契',
    harmonic: '和谐形态',
  }
  return map[id] || id
}

const getProgressColor = (score: number) => {
  if (score >= 80) return '#67c23a'
  if (score >= 60) return '#e6a23c'
  return '#f56c6c'
}

const formatMarketCap = (wanYuan: number | null | undefined) => {
  if (wanYuan == null) return '-'
  if (wanYuan >= 10000) return (wanYuan / 10000).toFixed(0) + '亿'
  return wanYuan.toFixed(0) + '万'
}
</script>

<style scoped>
.search-row {
  display: flex;
  gap: 12px;
}
.search-input {
  flex: 1;
}
.scan-btn {
  min-width: 120px;
}

.stock-overview {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
}
.stock-name {
  font-size: 20px;
  margin: 0 0 8px;
}
.stock-code {
  font-size: 14px;
  color: var(--el-text-color-secondary);
  font-weight: normal;
  margin-left: 8px;
}
.stock-meta {
  display: flex;
  align-items: center;
  gap: 12px;
}
.price {
  font-size: 18px;
  font-weight: 600;
}
.change {
  font-size: 16px;
  font-weight: 600;
}
.change.up { color: var(--el-color-danger); }
.change.down { color: var(--el-color-success); }

.composite-score {
  display: flex;
  align-items: center;
  gap: 16px;
}
.score-circle {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  border: 3px solid var(--el-border-color);
}
.score-circle.score-high { border-color: var(--el-color-success); }
.score-circle.score-medium { border-color: var(--el-color-warning); }
.score-circle.score-low { border-color: var(--el-color-danger); }
.score-value {
  font-size: 24px;
  font-weight: 700;
  line-height: 1;
}
.score-label {
  font-size: 11px;
  color: var(--el-text-color-secondary);
  margin-top: 2px;
}

.dimension-cards {
  margin-top: 20px;
}
.dimension-card {
  height: 100%;
}
.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
}
.dimension-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.dim-score .score {
  font-size: 36px;
  font-weight: 700;
  line-height: 1;
}
.score-high { color: var(--el-color-success); }
.score-medium { color: var(--el-color-warning); }
.score-low { color: var(--el-color-danger); }

.dim-details {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.detail-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
}
.detail-item .label {
  color: var(--el-text-color-secondary);
}
.detail-item .value {
  font-weight: 500;
}
.theory-item {
  gap: 8px;
}

.dim-keywords {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 4px;
}
.keyword-tag {
  font-size: 11px;
}
.dim-summary {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.5;
  margin-top: 4px;
}

.freshness-info {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 16px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  justify-content: center;
}

.empty-card {
  min-height: 300px;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
