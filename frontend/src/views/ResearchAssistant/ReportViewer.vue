<template>
  <Teleport to="body">
    <transition name="report-fade">
      <div v-if="visible" class="report-overlay">
        <!-- ====== Top Bar ====== -->
        <div class="report-topbar">
          <div class="topbar-left">
            <span class="topbar-stock-name">{{ stockName || '分析报告' }}</span>
            <span v-if="stockCode" class="topbar-stock-code">{{ stockCode }}</span>
            <span v-if="analysisType" class="topbar-type-tag">{{ analysisType }}</span>
          </div>
          <div class="topbar-right">
            <span v-if="reportDate" class="topbar-date">{{ reportDate }}</span>
            <button class="close-btn" @click="$emit('close')">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
        </div>

        <!-- ====== Tab Bar ====== -->
        <div class="report-tabs">
          <button
            v-for="tab in visibleTabs"
            :key="tab.key"
            :class="['report-tab', { active: activeTab === tab.key }]"
            @click="activeTab = tab.key"
          >
            <span class="tab-icon" v-html="tab.icon"></span>
            <span class="tab-label">{{ tab.label }}</span>
            <span v-if="tab.badge" class="tab-badge">{{ tab.badge }}</span>
          </button>
        </div>

        <!-- ====== Body ====== -->
        <div class="report-body">

          <!-- ========== OVERVIEW TAB ========== -->
          <div v-if="activeTab === 'overview'" class="tab-content">
            <!-- Report Cover Banner -->
            <div v-if="hasDecision" class="cover-banner" :class="decisionClass">
              <div class="cover-glow"></div>
              <div class="cover-body">
                <h1 class="cover-stock-name">{{ stockName || stockCode }}</h1>
                <div class="cover-meta-row">
                  <span v-if="stockCode" class="cover-code">{{ stockCode }}</span>
                  <span v-if="analysisType" class="cover-type">{{ analysisType }}</span>
                  <span v-if="reportDate" class="cover-date">{{ reportDate }}</span>
                </div>
                <div class="cover-decision-row">
                  <span class="cover-decision-badge" :class="decisionClass">{{ decisionText || '观望' }}</span>
                  <span class="cover-decision-summary">{{ decisionSummary }}</span>
                </div>
              </div>
            </div>

            <!-- KPI Dashboard Row -->
            <div v-if="hasDecision" class="kpi-row">
              <div class="kpi-card">
                <span class="kpi-label">置信度</span>
                <span class="kpi-value" :class="confidenceColor">{{ confidencePct !== null ? confidencePct + '%' : '--' }}</span>
              </div>
              <div class="kpi-card">
                <span class="kpi-label">风险评分</span>
                <span class="kpi-value" :class="riskColor">{{ riskScore !== null ? riskScore : '--' }}</span>
              </div>
              <div v-if="targetPrice" class="kpi-card">
                <span class="kpi-label">目标价位</span>
                <span class="kpi-value price">{{ targetPrice }}</span>
              </div>
              <div class="kpi-card">
                <span class="kpi-label">建议方向</span>
                <span class="kpi-value" :class="decisionClass">{{ decisionText || '观望' }}</span>
              </div>
            </div>

            <!-- Summary -->
            <div v-if="overviewSummary" class="overview-summary">
              <div class="summary-label">分析摘要</div>
              <div class="markdown-body" v-html="overviewSummary"></div>
            </div>

            <!-- Radar Chart -->
            <div v-if="radarReady" class="radar-section">
              <div class="section-label">四维分析雷达</div>
              <v-chart :option="radarOption" autoresize class="radar-chart" />
            </div>

            <!-- Section Quick Nav -->
            <div v-if="analysisTabs.length" class="section-nav">
              <div class="section-label">报告章节</div>
              <div class="section-nav-grid">
                <div
                  v-for="tab in analysisTabs"
                  :key="tab.key"
                  class="section-nav-card"
                  @click="activeTab = tab.key"
                >
                  <div class="nav-card-icon" v-html="tab.icon"></div>
                  <div class="nav-card-text">
                    <span class="nav-card-title">{{ tab.label }}</span>
                    <span class="nav-card-desc">{{ tab.desc }}</span>
                  </div>
                  <svg class="nav-card-arrow" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 18 15 12 9 6"/></svg>
                </div>
              </div>
            </div>

            <div v-if="!hasDecision && !overviewSummary" class="empty-state">
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M9 12h6m-3-3v6m-7 4h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"/></svg>
              <span>暂无综合概览数据</span>
            </div>
          </div>

          <!-- ========== ANALYSTS TAB ========== -->
          <div v-else-if="activeTab === 'analysts'" class="tab-content">
            <div class="phase-label">
              <span class="phase-badge parallel">并行分析</span>
              <span>四个维度同时采集，互不依赖</span>
            </div>
            <div class="analysis-grid grid-2col">
              <div v-for="section in tabSections('analysts')" :key="section.key" class="analysis-card">
                <div class="card-header" @click="toggleCard(section.key)">
                  <span class="card-icon" v-html="analystIcon(section.key)"></span>
                  <span class="card-title">{{ section.label }}</span>
                  <span class="card-char-count">{{ formatCharCount(section.charCount) }}</span>
                  <svg :class="['card-toggle', { open: !collapsedCards.has(section.key) }]" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>
                </div>
                <el-collapse-transition>
                  <div v-show="!collapsedCards.has(section.key)" class="card-body">
                    <div class="markdown-body" v-html="section.html"></div>
                  </div>
                </el-collapse-transition>
              </div>
            </div>
            <div v-if="!tabSections('analysts').length" class="empty-state">
              <span>暂无分析数据</span>
            </div>
          </div>

          <!-- ========== DECISION CHAIN TAB ========== -->
          <div v-else-if="activeTab === 'decision'" class="tab-content">
            <div class="phase-label">
              <span class="phase-badge serial">串行决策</span>
              <span>多空辩论 → 研究决策 → 交易执行</span>
            </div>
            <div class="chain-flow">
              <template v-for="(section, idx) in tabSections('decision')" :key="section.key">
                <div :class="['chain-card', { 'card-decision': isDecisionCard(section.key) }]">
                  <div class="chain-connector" v-if="idx > 0">
                    <svg width="24" height="20" viewBox="0 0 24 20"><path d="M12 0v14m-4-4l4 4 4-4" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>
                  </div>
                  <div class="card-header" @click="toggleCard(section.key)">
                    <span class="card-step">{{ idx + 1 }}</span>
                    <span class="card-title">{{ section.label }}</span>
                    <span class="card-char-count">{{ formatCharCount(section.charCount) }}</span>
                    <svg :class="['card-toggle', { open: !collapsedCards.has(section.key) }]" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>
                  </div>
                  <el-collapse-transition>
                    <div v-show="!collapsedCards.has(section.key)" class="card-body">
                      <div class="markdown-body" v-html="section.html"></div>
                    </div>
                  </el-collapse-transition>
                </div>
              </template>
            </div>
            <div v-if="!tabSections('decision').length" class="empty-state">
              <span>暂无投资决策数据</span>
            </div>
          </div>

          <!-- ========== RISK TAB ========== -->
          <div v-else-if="activeTab === 'risk'" class="tab-content">
            <div class="phase-label">
              <span class="phase-badge serial">串行决策</span>
              <span>风险评估辩论 → 风控决策 → 最终建议</span>
            </div>

            <!-- Risk Disclaimer Callout -->
            <div class="risk-callout">
              <div class="risk-callout-icon">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
              </div>
              <div class="risk-callout-content">
                <strong>风险提示</strong>
                <p>以下风险评估由 AI 模型自动生成，基于历史数据和公开信息。实际投资风险可能因市场变化、政策调整、突发事件等因素而显著不同。请结合自身风险承受能力独立判断。</p>
              </div>
            </div>

            <div class="chain-flow">
              <template v-for="(section, idx) in tabSections('risk')" :key="section.key">
                <div :class="['chain-card', {
                  'card-final': section.key === 'final_trade_decision',
                  'card-decision': isRiskDecisionCard(section.key)
                }]">
                  <div class="chain-connector" v-if="idx > 0">
                    <svg width="24" height="20" viewBox="0 0 24 20"><path d="M12 0v14m-4-4l4 4 4-4" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>
                  </div>
                  <div class="card-header" @click="toggleCard(section.key)">
                    <span class="card-step" :class="{ 'step-final': section.key === 'final_trade_decision' }">{{ idx + 1 }}</span>
                    <span class="card-title">{{ section.label }}</span>
                    <span v-if="section.key === 'risk_management_decision'" class="final-tag">最终决策</span>
                    <span class="card-char-count">{{ formatCharCount(section.charCount) }}</span>
                    <svg :class="['card-toggle', { open: !collapsedCards.has(section.key) }]" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>
                  </div>
                  <el-collapse-transition>
                    <div v-show="!collapsedCards.has(section.key)" class="card-body">
                      <div class="markdown-body" v-html="section.html"></div>
                    </div>
                  </el-collapse-transition>
                </div>
              </template>
            </div>
            <div v-if="!tabSections('risk').length" class="empty-state">
              <span>暂无风险评估数据</span>
            </div>
          </div>

        </div>

        <!-- ====== Footer ====== -->
        <div class="report-footer">
          <div class="footer-main">
            <div class="footer-brand">
              <span class="footer-logo">智投罗盘</span>
              <span class="footer-divider">|</span>
              <span class="footer-label">AI 智能投研报告</span>
            </div>
            <div class="footer-meta">
              <span v-if="reportDateTime" class="footer-item">
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
                生成时间 {{ reportDateTime }}
              </span>
              <span class="footer-item">数据仅供参考，不构成投资建议</span>
            </div>
          </div>
          <div class="footer-disclaimer">
            本报告由 AI 智能投研系统自动生成，基于公开市场数据和分析师模型推理。报告内容不构成任何形式的投资建议、推荐或承诺。投资有风险，入市需谨慎。AI 生成内容可能存在偏差或错误，请结合自身判断独立决策。
          </div>
        </div>
      </div>
    </transition>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { marked } from 'marked'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { GaugeChart, RadarChart } from 'echarts/charts'
import { CanvasRenderer } from 'echarts/renderers'

use([GaugeChart, RadarChart, CanvasRenderer])

const props = defineProps<{
  visible: boolean
  reportData: any
  title: string
}>()

defineEmits<{ close: [] }>()

const activeTab = ref('overview')
const collapsedCards = ref(new Set<string>())

watch(() => props.reportData, () => {
  activeTab.value = 'overview'
  collapsedCards.value = new Set()
}, { deep: true })

function renderMarkdown(text: string): string {
  if (!text) return ''
  try { return marked.parse(text) as string } catch { return `<pre>${text}</pre>` }
}

function formatCharCount(n: number): string {
  return n > 1000 ? (n / 1000).toFixed(1) + 'k' : String(n)
}

function getReports(): Record<string, any> {
  const d = props.reportData
  const reports = d?.reports || d?.state?.reports || d?.result?.reports || {}
  if (Object.keys(reports).length > 0) return reports
  const topKeys = ['market_report','fundamentals_report','news_report','sentiment_report',
    'bull_researcher','bear_researcher','research_team_decision',
    'trader_investment_plan','investment_plan','final_trade_decision',
    'risky_analyst','safe_analyst','neutral_analyst','risk_management_decision']
  const extracted: Record<string, any> = {}
  for (const k of topKeys) {
    if (d?.[k] && typeof d[k] === 'string' && d[k].trim().length > 10) extracted[k] = d[k]
  }
  if (Object.keys(extracted).length > 0) return extracted
  const legacy = d?.report || d?.result?.report || d?.ai_report?.summary || ''
  if (legacy && typeof legacy === 'string' && legacy.trim().length > 10) return { _legacy_report: legacy.trim() }
  return {}
}

function getReportContent(key: string): string | null {
  const reports = getReports()
  const content = reports[key]
  if (!content) return null
  if (typeof content === 'string' && content.trim().length > 10) return content.trim()
  if (typeof content === 'object') {
    const s = JSON.stringify(content)
    if (s.length > 10 && s !== '{}' && s !== '[]') return s
  }
  return null
}

// ==================== Stock Info ====================
function normalizeDisplayText(value: unknown): string {
  const text = String(value ?? '').trim()
  if (!text) return ''
  const lowered = text.toLowerCase()
  if (['null', 'none', 'undefined', 'unknown', 'nan'].includes(lowered)) return ''
  return text
}

const parsedTitle = computed(() => {
  const raw = normalizeDisplayText(props.title)
  if (!raw) return { stockName: '', analysisLabel: '' }
  const [stockName = '', analysisLabel = ''] = raw.split(' - ')
  return {
    stockName: normalizeDisplayText(stockName),
    analysisLabel: normalizeDisplayText(analysisLabel)
  }
})

const stockName = computed(() => {
  const d = props.reportData
  const fallbackCode = normalizeDisplayText(d?.stock_code || d?.stock_symbol || '')
  return normalizeDisplayText(
    d?.stock_name ||
      d?.quick_profile?.stock_name ||
      d?.result?.stock_name ||
      parsedTitle.value.stockName ||
      fallbackCode ||
      ''
  )
})
const stockCode = computed(() => {
  const d = props.reportData
  return normalizeDisplayText(d?.stock_code || d?.stock_symbol || d?.result?.stock_code || '')
})
const analysisType = computed(() => {
  if (props.reportData?.analysis_type === 'technical') return '技术分析'
  if (props.reportData?.analysis_type === 'sentiment') return '舆情分析'
  if (parsedTitle.value.analysisLabel) return parsedTitle.value.analysisLabel
  return '多智能体分析'
})
const reportDate = computed(() => {
  const d = props.reportData
  const dt = d?.completed_at || d?.created_at || d?.analysis_date || ''
  if (!dt) return ''
  try { return new Date(dt).toLocaleDateString('zh-CN') } catch { return dt }
})
const reportDateTime = computed(() => {
  const d = props.reportData
  const dt = d?.completed_at || d?.created_at || ''
  if (!dt) return ''
  try { return new Date(dt).toLocaleString('zh-CN') } catch { return dt }
})

// ==================== Decision ====================
function getDecisionAction(): string {
  const d = props.reportData
  const detailed = d?.decision || d?.result?.decision || d?.detailed_analysis || d?.result?.detailed_analysis
  const extractActionLabel = (value: unknown): string => {
    const text = normalizeDisplayText(value)
    if (!text) return ''

    const directMatch = text.match(/(买入|卖出|持有|观望)/)
    if (directMatch) return directMatch[1]

    return text.length <= 8 ? text : ''
  }

  const detailedAction = extractActionLabel(detailed?.action)
  if (detailedAction) return detailedAction

  const riskDecisionReport = getReportContent('risk_management_decision')
  if (riskDecisionReport) {
    const reportMatch = riskDecisionReport.match(/(?:最终建议|裁决立场|建议方向|投资建议)[：:]\s*(买入|卖出|持有|观望)/)
    if (reportMatch) return reportMatch[1]
  }

  const resultRecommendation = extractActionLabel(d?.result?.recommendation)
  if (resultRecommendation) return resultRecommendation

  const recommendation = extractActionLabel(d?.recommendation)
  if (recommendation) return recommendation

  const reportStr = d?.report || d?.result?.report || ''
  const m = reportStr.match(/(?:action|decision|建议|决策)[：:]\s*(买入|卖出|持有|观望)/i)
  return m ? m[1].trim() : ''
}

function getDetailedAnalysis(): Record<string, any> {
  const d = props.reportData
  return d?.decision || d?.result?.decision || d?.detailed_analysis || d?.result?.detailed_analysis || {}
}

const detailed = computed(() => getDetailedAnalysis())

const decisionText = computed(() => getDecisionAction())
const hasDecision = computed(() => !!(decisionText.value || detailed.value.confidence || detailed.value.risk_score))

const decisionClass = computed(() => {
  const t = decisionText.value
  if (/买入|buy/i.test(t)) return 'decision-buy'
  if (/卖出|sell/i.test(t)) return 'decision-sell'
  if (/持有|hold/i.test(t)) return 'decision-hold'
  return 'decision-neutral'
})

const decisionSummary = computed(() => {
  const d = detailed.value
  if (d?.reasoning) {
    const r = d.reasoning
    return r.length > 80 ? r.slice(0, 80) + '...' : r
  }
  const d2 = props.reportData
  if (d2?.summary) return d2.summary.length > 80 ? d2.summary.slice(0, 80) + '...' : d2.summary
  return ''
})

const confidencePct = computed(() => {
  const v = detailed.value?.confidence ?? detailed.value?.confidence_score
  if (v == null) return null
  const n = Number(v)
  return n <= 1 ? Math.round(n * 100) : Math.round(n)
})

const riskScore = computed(() => {
  const v = detailed.value?.risk_score ?? detailed.value?.risk
  if (v == null) return null
  return Math.round(Number(v))
})

const targetPrice = computed(() => {
  return detailed.value?.target_price || null
})

const confidenceColor = computed(() => {
  const p = confidencePct.value ?? 0
  return p >= 70 ? 'color-buy' : p >= 40 ? 'color-hold' : 'color-sell'
})

const riskColor = computed(() => {
  const s = riskScore.value ?? 0
  return s >= 70 ? 'color-sell' : s >= 40 ? 'color-hold' : 'color-buy'
})

const overviewSummary = computed(() => {
  const d = props.reportData
  const finalDecision = getReportContent('risk_management_decision')
    || getReportContent('final_trade_decision')
  if (finalDecision) return renderMarkdown(finalDecision)
  if (d?.summary && typeof d.summary === 'string' && d.summary.trim()) {
    return renderMarkdown(d.summary.trim())
  }
  if (d?.result?.summary && typeof d.result.summary === 'string' && d.result.summary.trim()) {
    return renderMarkdown(d.result.summary.trim())
  }
  const report = d?.report || d?.result?.report
  if (report && typeof report === 'string') return renderMarkdown(report)
  if (d?.ai_report?.summary) return renderMarkdown(d.ai_report.summary)
  if (d?.result?.ai_report?.summary) return renderMarkdown(d.result.ai_report.summary)
  if (d?.detailed_analysis?.reasoning) return renderMarkdown(`## 决策理由\n\n${d.detailed_analysis.reasoning}`)
  const legacyReport = getReportContent('_legacy_report')
  if (legacyReport) return renderMarkdown(legacyReport)
  return ''
})

// ==================== Radar Chart ====================
function extractScoreFromReport(text: string | null): number {
  if (!text) return 0
  const scoreMatch = text.match(/(?:score|评分|得分|rating)[：:]\s*(\d+\.?\d*)/i)
  if (scoreMatch) {
    const s = parseFloat(scoreMatch[1])
    return Math.min(100, Math.max(0, s > 10 ? s : s * 10))
  }
  const hasBold = (text.match(/\*\*/g) || []).length >= 4
  const hasList = /^[-*]\s/m.test(text)
  const hasTable = /\|.*\|.*\|/.test(text)
  let score = 40
  if (hasBold) score += 15
  if (hasList) score += 15
  if (hasTable) score += 15
  score += Math.min(15, Math.floor(text.length / 200))
  return Math.min(100, score)
}

const radarReady = computed(() => {
  return ['market_report','fundamentals_report','news_report','sentiment_report']
    .some(k => getReportContent(k))
})

const radarOption = computed(() => {
  const keys = ['market_report','fundamentals_report','news_report','sentiment_report']
  const labels: Record<string, string> = {
    market_report: '市场技术',
    fundamentals_report: '基本面',
    news_report: '新闻动态',
    sentiment_report: '社媒情绪',
  }
  const values = keys.map(k => extractScoreFromReport(getReportContent(k)))
  // Use CSS variable-aware colors; dark as default, light overrides via media
  return {
    radar: {
      indicator: keys.map(k => ({ name: labels[k] || k, max: 100 })),
      center: ['50%', '55%'],
      radius: '70%',
      axisName: { color: '#94A3B8', fontSize: 11, fontFamily: 'IBM Plex Mono, monospace' },
      splitArea: { areaStyle: { color: ['rgba(34,197,94,0.02)', 'rgba(34,197,94,0.02)'] } },
      splitLine: { lineStyle: { color: '#1E293B' } },
      axisLine: { lineStyle: { color: '#334155' } },
    },
    series: [{
      type: 'radar',
      data: [{ value: values, name: '分析维度', areaStyle: { color: 'rgba(34,197,94,0.15)' },
        lineStyle: { color: '#22C55E', width: 2 },
        itemStyle: { color: '#22C55E' },
        symbol: 'circle', symbolSize: 5,
      }],
      emphasis: { lineStyle: { width: 3 } },
    }],
  }
})

// ==================== Tab Definitions ====================
interface TabSection {
  key: string
  label: string
  content: string
  html: string
  charCount: number
}

const reportLabels: Record<string, string> = {
  market_report: '市场分析',
  fundamentals_report: '基本面分析',
  news_report: '新闻分析',
  sentiment_report: '社交媒体分析',
  investment_plan: '投资计划',
  trader_investment_plan: '交易员执行计划',
  final_trade_decision: '风险裁决镜像',
  bull_researcher: '看涨研究员',
  bear_researcher: '看跌研究员',
  research_team_decision: '研究经理裁决',
  risky_analyst: '激进风险分析师',
  safe_analyst: '保守风险分析师',
  neutral_analyst: '中性风险分析师',
  risk_management_decision: '风险管理裁决',
}

const analystIcons: Record<string, string> = {
  market_report: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#22C55E" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
  fundamentals_report: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#3B82F6" stroke-width="2"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>',
  news_report: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#F59E0B" stroke-width="2"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg>',
  sentiment_report: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#8B5CF6" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>',
}

function analystIcon(key: string): string {
  return analystIcons[key] || ''
}

const tabConfigs = [
  {
    key: 'analysts',
    label: '多维分析',
    desc: '市场、基本面、新闻、社媒四大并行维度',
    icon: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/></svg>',
    reportKeys: ['market_report', 'fundamentals_report', 'news_report', 'sentiment_report'],
  },
  {
    key: 'decision',
    label: '投资决策链',
    desc: '多空辩论 → 研究裁决 → 计划 → 交易执行',
    icon: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 18 15 12 9 6"/></svg>',
    reportKeys: ['bull_researcher', 'bear_researcher', 'research_team_decision', 'investment_plan', 'trader_investment_plan'],
  },
  {
    key: 'risk',
    label: '风险评估与决策',
    desc: '风险辩论 → 风控裁决 → 最终建议',
    icon: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
    reportKeys: ['risky_analyst', 'safe_analyst', 'neutral_analyst', 'risk_management_decision'],
  },
]

const analysisTabs = computed(() => {
  return tabConfigs.filter(t => t.reportKeys.some(k => getReportContent(k)))
})

const visibleTabs = computed(() => {
  const overviewTab = {
    key: 'overview',
    label: '综合概览',
    icon: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="2" x2="12" y2="12"/><line x1="12" y1="12" x2="20" y2="12"/></svg>',
    badge: null as number | null,
  }
  return [
    overviewTab,
    ...analysisTabs.value.map(t => ({
      key: t.key,
      label: t.label,
      icon: t.icon,
      badge: t.reportKeys.filter(k => getReportContent(k)).length as number,
    })),
  ]
})

function tabSections(tabKey: string): TabSection[] {
  const cfg = tabConfigs.find(t => t.key === tabKey)
  if (!cfg) return []
  return cfg.reportKeys
    .map(key => {
      const content = getReportContent(key)
      if (!content) return null
      return { key, label: reportLabels[key] || key, content, html: renderMarkdown(content), charCount: content.length }
    })
    .filter(Boolean) as TabSection[]
}

function isDecisionCard(key: string): boolean {
  return ['research_team_decision', 'investment_plan', 'trader_investment_plan'].includes(key)
}

function isRiskDecisionCard(key: string): boolean {
  return key === 'risk_management_decision'
}

function toggleCard(key: string) {
  if (collapsedCards.value.has(key)) collapsedCards.value.delete(key)
  else collapsedCards.value.add(key)
}
</script>

<style scoped>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@300;400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600;700&display=swap');

/* ====== Overlay ====== */
.report-overlay {
  position: fixed;
  inset: 0;
  z-index: 2000;
  background: var(--bg-primary);
  display: flex;
  flex-direction: column;
  font-family: 'IBM Plex Sans', system-ui, -apple-system, sans-serif;
  color: var(--text-primary);
}
.report-fade-enter-active, .report-fade-leave-active { transition: opacity 0.25s; }
.report-fade-enter-from, .report-fade-leave-to { opacity: 0; }

/* ====== Top Bar ====== */
.report-topbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 28px;
  height: 56px;
  min-height: 56px;
  background: var(--bg-primary);
  border-bottom: 1px solid var(--border-color);
  position: relative;
  z-index: 10;
}
.topbar-left { display: flex; align-items: baseline; gap: 10px; }
.topbar-stock-name {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 18px;
  font-weight: 600;
  color: var(--text-primary);
}
.topbar-stock-code {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 13px;
  color: var(--text-tertiary);
}
.topbar-type-tag {
  font-size: 11px;
  padding: 2px 10px;
  border-radius: 10px;
  background: var(--color-buy-bg);
  color: var(--color-accent);
  border: 1px solid var(--color-buy-bg);
}
.topbar-right { display: flex; align-items: center; gap: 14px; }
.topbar-date { font-size: 12px; color: var(--text-tertiary); font-family: 'IBM Plex Mono', monospace; }
.close-btn {
  display: flex; align-items: center; justify-content: center;
  width: 32px; height: 32px; border-radius: 50%;
  background: transparent; border: 1px solid var(--border-color-strong); color: var(--text-secondary);
  cursor: pointer; transition: all 0.2s;
}
.close-btn:hover { border-color: var(--color-sell); color: var(--color-sell); background: var(--color-sell-bg); }

/* ====== Tabs ====== */
.report-tabs {
  display: flex;
  gap: 0;
  padding: 0 28px;
  background: var(--bg-primary);
  border-bottom: 1px solid var(--border-color);
  overflow-x: auto;
  position: relative;
  z-index: 9;
}
.report-tab {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 12px 18px;
  cursor: pointer;
  border: none;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--text-tertiary);
  transition: all 0.2s;
  user-select: none;
  white-space: nowrap;
  font-family: 'IBM Plex Sans', system-ui, sans-serif;
  font-size: 13px;
}
.report-tab:hover { color: var(--text-primary); border-bottom-color: var(--border-color-strong); }
.report-tab.active { color: var(--color-accent); border-bottom-color: var(--color-accent); }
.tab-icon { display: flex; align-items: center; }
.tab-label { font-weight: 500; }
.tab-badge {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 8px;
  background: var(--color-buy-bg);
  color: var(--color-accent);
}

/* ====== Body ====== */
.report-body {
  flex: 1;
  overflow-y: auto;
  padding: 24px 28px 48px;
}
.tab-content { max-width: 860px; margin: 0 auto; }

/* ====== Cover Banner ====== */
.cover-banner {
  position: relative;
  border-radius: 16px;
  padding: 32px 36px;
  margin-bottom: 24px;
  overflow: hidden;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color-strong);
}
.cover-glow {
  position: absolute;
  top: -60%; left: -60%; width: 220%; height: 220%;
  pointer-events: none;
  opacity: 0.06;
  transition: opacity 0.5s;
}
.cover-banner.decision-buy .cover-glow {
  background: radial-gradient(circle at 30% 50%, #EF4444 0%, transparent 60%);
}
.cover-banner.decision-sell .cover-glow {
  background: radial-gradient(circle at 30% 50%, #22C55E 0%, transparent 60%);
}
.cover-banner.decision-hold .cover-glow {
  background: radial-gradient(circle at 30% 50%, #F59E0B 0%, transparent 60%);
}
.cover-banner.decision-neutral .cover-glow {
  background: radial-gradient(circle at 30% 50%, #64748B 0%, transparent 60%);
}
.cover-body {
  position: relative; z-index: 1;
  display: flex; flex-direction: column; gap: 12px;
}
.cover-stock-name {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 28px; font-weight: 700;
  margin: 0;
  color: var(--text-primary);
}
.cover-meta-row {
  display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
}
.cover-code {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 14px; color: var(--text-tertiary);
  padding: 2px 10px; border-radius: 6px;
  background: var(--bg-tertiary); border: 1px solid var(--border-color);
}
.cover-type {
  font-size: 12px; color: var(--color-accent);
  padding: 2px 10px; border-radius: 6px;
  background: var(--color-buy-bg); border: 1px solid var(--color-buy-bg);
}
.cover-date {
  font-size: 12px; color: var(--text-tertiary);
  font-family: 'IBM Plex Mono', monospace;
}
.cover-decision-row {
  display: flex; align-items: center; gap: 16px; flex-wrap: wrap;
  margin-top: 4px;
}
.cover-decision-badge {
  display: inline-flex;
  font-family: 'IBM Plex Mono', monospace;
  font-size: 20px; font-weight: 700;
  padding: 10px 28px; border-radius: 12px;
  letter-spacing: 0.04em;
}
.cover-decision-badge.decision-buy {
  background: linear-gradient(135deg, rgba(239,68,68,0.2), rgba(239,68,68,0.1));
  color: #ef4444; border: 1px solid rgba(239,68,68,0.3);
  box-shadow: 0 0 30px rgba(239,68,68,0.15);
}
.cover-decision-badge.decision-sell {
  background: linear-gradient(135deg, rgba(34,197,94,0.2), rgba(34,197,94,0.1));
  color: #22c55e; border: 1px solid rgba(34,197,94,0.3);
  box-shadow: 0 0 30px rgba(34,197,94,0.15);
}
.cover-decision-badge.decision-hold {
  background: linear-gradient(135deg, rgba(245,158,11,0.2), rgba(245,158,11,0.1));
  color: var(--color-hold); border: 1px solid rgba(245,158,11,0.3);
  box-shadow: 0 0 30px rgba(245,158,11,0.15);
}
.cover-decision-badge.decision-neutral {
  background: linear-gradient(135deg, rgba(148,163,184,0.15), rgba(148,163,184,0.08));
  color: var(--text-secondary); border: 1px solid var(--border-color-strong);
}
.cover-decision-summary {
  font-size: 13px; color: var(--text-secondary); max-width: 420px;
  line-height: 1.6;
}

/* ====== KPI Row ====== */
.kpi-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 24px;
}
.kpi-card {
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.kpi-label {
  font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em;
  color: var(--text-tertiary);
  font-family: 'IBM Plex Mono', monospace;
}
.kpi-value {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 26px; font-weight: 700;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
  line-height: 1.4;
  word-break: break-word;
}
.kpi-value.color-buy { color: var(--color-buy); }
.kpi-value.color-sell { color: var(--color-sell); }
.kpi-value.color-hold { color: var(--color-hold); }
.kpi-value.decision-buy { color: #ef4444; }
.kpi-value.decision-sell { color: #22c55e; }
.kpi-value.decision-hold { color: var(--color-hold); }
.kpi-value.decision-neutral { color: var(--text-secondary); }
.kpi-value.price { color: var(--color-hold); }

/* ====== Summary ====== */
.overview-summary {
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 20px 24px;
  margin-bottom: 24px;
}
.summary-label,
.section-label {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 11px; color: var(--text-tertiary);
  text-transform: uppercase; letter-spacing: 0.06em;
}

.summary-label { margin-bottom: 12px; }
.section-label { margin-bottom: 12px; }

/* ====== Radar ====== */
.radar-section {
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 16px 20px;
  margin-bottom: 24px;
}
.radar-chart { width: 100%; height: 260px; }

/* ====== Section Nav Grid ====== */
.section-nav { margin-bottom: 0; }
.section-nav-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
}
.section-nav-card {
  display: flex; align-items: center; gap: 14px;
  padding: 18px 20px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.2s;
}
.section-nav-card:hover {
  border-color: var(--color-accent);
  background: var(--color-buy-bg);
  transform: translateY(-1px);
}
.nav-card-icon { display: flex; color: var(--color-accent); flex-shrink: 0; }
.nav-card-text { flex: 1; display: flex; flex-direction: column; gap: 2px; }
.nav-card-title { font-size: 14px; font-weight: 600; color: var(--text-primary); }
.nav-card-desc { font-size: 12px; color: var(--text-tertiary); }
.nav-card-arrow { color: var(--text-tertiary); flex-shrink: 0; transition: transform 0.2s; }
.section-nav-card:hover .nav-card-arrow { transform: translateX(3px); color: var(--color-accent); }

/* ====== Empty State ====== */
.empty-state {
  display: flex; flex-direction: column; align-items: center; gap: 12px;
  padding: 48px 0; color: var(--text-tertiary); font-size: 14px;
}

/* ====== Phase Label ====== */
.phase-label {
  display: flex; align-items: center; gap: 12px;
  margin-bottom: 20px; font-size: 13px; color: var(--text-tertiary);
}
.phase-badge {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 10px; font-weight: 600; padding: 3px 10px;
  border-radius: 12px; text-transform: uppercase; letter-spacing: 0.05em;
}
.phase-badge.parallel {
  background: rgba(59,130,246,0.15); color: #3B82F6; border: 1px solid rgba(59,130,246,0.3);
}
.phase-badge.serial {
  background: rgba(139,92,246,0.15); color: #8B5CF6; border: 1px solid rgba(139,92,246,0.3);
}

/* ====== Risk Callout ====== */
.risk-callout {
  display: flex; gap: 14px;
  padding: 16px 20px;
  margin-bottom: 20px;
  border-radius: 10px;
  background: rgba(245,158,11,0.06);
  border: 1px solid rgba(245,158,11,0.2);
}
.risk-callout-icon {
  flex-shrink: 0;
  width: 36px; height: 36px;
  display: flex; align-items: center; justify-content: center;
  border-radius: 50%;
  background: rgba(245,158,11,0.12);
  color: var(--color-hold);
}
.risk-callout-content strong {
  display: block;
  font-size: 13px; font-weight: 600;
  color: var(--color-hold);
  margin-bottom: 4px;
}
.risk-callout-content p {
  margin: 0;
  font-size: 13px; line-height: 1.7;
  color: var(--text-secondary);
}

/* ====== Analysis Grid ====== */
.analysis-grid { display: grid; gap: 16px; }
.analysis-grid.grid-2col { grid-template-columns: repeat(2, 1fr); }

/* ====== Chain Flow ====== */
.chain-flow {
  display: flex; flex-direction: column;
}
.chain-connector {
  display: flex; justify-content: center; padding: 0;
  margin: -4px 0;
  color: var(--text-tertiary);
}

/* ====== Cards ====== */
.analysis-card, .chain-card {
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 10px;
  overflow: hidden;
  transition: all 0.2s;
}
.analysis-card:hover, .chain-card:hover { border-color: var(--border-color-strong); }

.chain-card.card-decision {
  border-color: rgba(245,158,11,0.2);
  box-shadow: 0 0 12px rgba(245,158,11,0.03);
}
.chain-card.card-decision:hover { border-color: rgba(245,158,11,0.4); }

.chain-card.card-final {
  border-color: rgba(34,197,94,0.3);
  border-width: 1.5px;
  box-shadow: 0 0 24px rgba(34,197,94,0.06);
}
.chain-card.card-final:hover { border-color: var(--color-accent); box-shadow: 0 0 32px rgba(34,197,94,0.1); }

.card-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 13px 18px;
  cursor: pointer;
  user-select: none;
  transition: background 0.15s;
}
.card-header:hover { background: var(--border-color-light); }
.card-icon { display: flex; flex-shrink: 0; }
.card-title {
  flex: 1;
  font-family: 'IBM Plex Mono', monospace;
  font-size: 13px; font-weight: 500; color: var(--text-primary);
}
.card-toggle {
  flex-shrink: 0; color: var(--text-tertiary);
  transition: transform 0.2s;
}
.card-toggle.open { transform: rotate(180deg); }
.card-step {
  display: flex; align-items: center; justify-content: center;
  width: 22px; height: 22px; border-radius: 50%;
  background: var(--bg-tertiary); color: var(--text-secondary);
  font-family: 'IBM Plex Mono', monospace;
  font-size: 11px; font-weight: 600; flex-shrink: 0;
}
.card-step.step-final {
  background: var(--color-buy-bg); color: var(--color-accent);
}
.final-tag {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 9px; font-weight: 600;
  padding: 2px 8px; border-radius: 10px;
  background: var(--color-buy-bg); color: var(--color-accent);
  border: 1px solid var(--color-buy-bg);
  text-transform: uppercase; letter-spacing: 0.03em;
}
.card-char-count {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 10px; color: var(--text-tertiary); flex-shrink: 0;
}
.card-body {
  padding: 0 18px 18px;
  font-size: 14px; line-height: 1.8; color: var(--text-primary);
}
.card-body :deep(p) { margin: 8px 0; }
.card-body :deep(strong) { color: var(--text-primary); }

/* ====== Markdown ====== */
.markdown-body :deep(h1) {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 20px; color: var(--text-primary);
  margin: 16px 0 10px; padding-bottom: 8px;
  border-bottom: 1px solid var(--border-color);
}
.markdown-body :deep(h2) {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 17px; color: var(--text-primary);
  margin: 14px 0 8px;
}
.markdown-body :deep(h3) {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 15px; color: var(--text-primary);
  margin: 12px 0 6px;
}
.markdown-body :deep(p) { margin: 8px 0; color: var(--text-primary); }
.markdown-body :deep(strong) { color: var(--text-primary); font-weight: 600; }
.markdown-body :deep(ul), .markdown-body :deep(ol) { padding-left: 20px; margin: 8px 0; }
.markdown-body :deep(li) { margin: 4px 0; color: var(--text-primary); }
.markdown-body :deep(code) {
  font-family: 'IBM Plex Mono', monospace;
  background: var(--bg-tertiary); padding: 2px 6px;
  border-radius: 4px; font-size: 13px; color: var(--color-accent);
}
.markdown-body :deep(pre) {
  background: var(--bg-tertiary); padding: 14px; border-radius: 8px;
  overflow-x: auto; font-size: 13px; border: 1px solid var(--border-color);
}
.markdown-body :deep(pre code) { background: none; padding: 0; color: var(--text-primary); }
.markdown-body :deep(blockquote) {
  border-left: 3px solid var(--color-accent);
  padding-left: 14px; margin: 10px 0; color: var(--text-secondary);
}
.markdown-body :deep(table) {
  width: 100%; border-collapse: collapse; margin: 12px 0; font-size: 13px;
  font-variant-numeric: tabular-nums;
  border: 1px solid var(--border-color); border-radius: 8px; overflow: hidden;
}
.markdown-body :deep(th) {
  text-align: left; padding: 10px 14px;
  background: var(--bg-tertiary); color: var(--text-secondary);
  font-family: 'IBM Plex Mono', monospace;
  font-size: 11px; font-weight: 600;
  text-transform: uppercase; letter-spacing: 0.05em;
  border-bottom: 2px solid var(--border-color-strong);
  white-space: nowrap;
}
.markdown-body :deep(td) {
  padding: 9px 14px; border-bottom: 1px solid var(--border-color); color: var(--text-primary);
  font-family: 'IBM Plex Mono', monospace; font-size: 13px;
}
.markdown-body :deep(tr:nth-child(even) td) { background: var(--border-color-light); }
.markdown-body :deep(tr:hover td) { background: var(--color-buy-bg); }
.markdown-body :deep(td:last-child) { text-align: right; }
.markdown-body :deep(a) { color: var(--color-accent); text-decoration: none; }
.markdown-body :deep(a:hover) { text-decoration: underline; }
.markdown-body :deep(hr) { border: none; border-top: 1px solid var(--border-color); margin: 16px 0; }

/* ====== Report Footer ====== */
.report-footer {
  padding: 16px 28px 20px;
  background: var(--bg-primary);
  border-top: 1px solid var(--border-color);
  position: relative;
  z-index: 10;
}
.footer-main {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}
.footer-brand {
  display: flex;
  align-items: center;
  gap: 8px;
}
.footer-logo {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-accent);
}
.footer-divider { color: var(--text-tertiary); }
.footer-label {
  font-family: 'IBM Plex Sans', system-ui, sans-serif;
  font-size: 11px;
  color: var(--text-tertiary);
}
.footer-meta {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}
.footer-item {
  display: flex;
  align-items: center;
  gap: 4px;
  font-family: 'IBM Plex Mono', monospace;
  font-size: 11px;
  color: var(--text-tertiary);
}
.footer-disclaimer {
  font-family: 'IBM Plex Sans', system-ui, sans-serif;
  font-size: 11px;
  line-height: 1.6;
  color: var(--text-secondary);
  border-top: 1px solid var(--border-color);
  padding-top: 10px;
}

/* ====== Responsive ====== */
@media (max-width: 768px) {
  .analysis-grid.grid-2col { grid-template-columns: 1fr; }
  .kpi-row { grid-template-columns: repeat(2, 1fr); }
  .report-topbar { padding: 0 16px; }
  .report-tabs { padding: 0 12px; }
  .report-body { padding: 20px 16px 40px; }
  .cover-banner { padding: 20px 18px; }
  .cover-stock-name { font-size: 22px; }
  .cover-decision-row { flex-direction: column; align-items: flex-start; gap: 8px; }
  .section-nav-grid { grid-template-columns: 1fr; }
  .report-footer { padding: 12px 16px 16px; }
  .footer-main { flex-direction: column; align-items: flex-start; }
}
@media (max-width: 375px) {
  .report-topbar { padding: 0 12px; }
  .topbar-stock-name { font-size: 15px; }
  .report-tabs { padding: 0 8px; overflow-x: auto; }
  .report-tab { padding: 10px 12px; font-size: 12px; }
  .report-body { padding: 16px 12px 32px; }
  .tab-content { max-width: 100%; }
  .kpi-row { grid-template-columns: 1fr 1fr; }
  .kpi-value { font-size: 20px; }
  .cover-stock-name { font-size: 18px; }
}
@media (min-width: 769px) and (max-width: 1024px) {
  .tab-content { max-width: 720px; }
}
@media (min-width: 1441px) {
  .tab-content { max-width: 1000px; }
  .kpi-row { grid-template-columns: repeat(4, 1fr); }
  .analysis-grid.grid-2col { gap: 20px; }
  .section-nav-grid { grid-template-columns: repeat(3, 1fr); }
}

/* ====== Print Styles ====== */
@media print {
  .report-overlay {
    position: static;
    background: #fff;
    color: #1a1a1a;
  }
  .report-topbar, .report-footer { background: #fff; }
  .report-topbar { border-bottom: 2px solid #000; }
  .topbar-stock-name { color: #000; }
  .topbar-stock-code, .topbar-date, .topbar-type-tag { color: #666; }
  .close-btn, .report-tabs { display: none; }
  .report-body { overflow: visible; padding: 20px 0; }
  .tab-content { max-width: 100%; }
  .cover-banner { background: #f9fafb; border: 2px solid #000; break-inside: avoid; }
  .kpi-card, .analysis-card, .chain-card {
    background: #fff; border: 1px solid #ddd;
    break-inside: avoid;
  }
  .card-body { display: block !important; }
  .markdown-body :deep(*) { color: #1a1a1a !important; }
  .markdown-body :deep(h1), .markdown-body :deep(h2), .markdown-body :deep(h3) {
    color: #000 !important; border-color: #ccc !important;
  }
  .markdown-body :deep(table) { border-color: #ccc !important; }
  .markdown-body :deep(th) { background: #eee !important; color: #333 !important; border-color: #ccc !important; }
  .markdown-body :deep(td) { color: #333 !important; border-color: #ddd !important; }
  .markdown-body :deep(pre) { background: #f5f5f5 !important; border: 1px solid #ddd !important; }
  .markdown-body :deep(code) { background: #f5f5f5 !important; color: #333 !important; }
  .report-footer { border-top: 1px solid #ccc; color: #666; }
  .footer-disclaimer { color: #999; }
  .radar-chart { max-height: 300px; }
}
</style>
