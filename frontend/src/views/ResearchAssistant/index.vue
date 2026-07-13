<template>
  <div class="research-assistant ta-page">
    <!-- 页面标题 -->
    <div class="page-header ta-page-header ta-page-header--sticky">
      <div class="header-content ta-page-header__left">
        <div class="title-section">
          <h1 class="page-title ta-page-title">
            <el-icon class="title-icon"><ChatDotRound /></el-icon>
            智能投研
          </h1>
          <p class="page-description ta-page-subtitle">
            输入股票代码或概念，对目标股票进行多维度深度分析
          </p>
        </div>
      </div>
    </div>

    <!-- 搜索栏 -->
    <div class="search-section ta-section">
      <el-card class="search-card ta-card" shadow="hover">
        <div class="search-command-shell">
          <div class="search-command-shell__glow"></div>
          <div class="search-row">
            <button
              type="button"
              class="search-mode-toggle"
              :class="`is-${searchKind}`"
              :aria-label="searchKind === 'exact' ? '切换到 AI 搜索' : '切换到精确搜索'"
              @click="toggleSearchKind"
            >
              <span class="search-mode-toggle__icon-wrap">
                <el-icon class="search-mode-toggle__icon"><Sort /></el-icon>
              </span>
              <span class="search-mode-toggle__meta">
                <transition name="search-mode-fade" mode="out-in">
                  <span :key="searchKind" class="search-mode-toggle__text">
                    {{ searchKind === 'exact' ? '精确搜索' : 'AI搜索' }}
                  </span>
                </transition>
              </span>
            </button>

            <div class="search-input-frame">
              <el-input
                v-model="searchText"
                :placeholder="searchPlaceholder"
                size="large"
                clearable
                @keyup.enter="handleSearch"
                class="search-input"
              >
                <template #prefix>
                  <el-icon><Search /></el-icon>
                </template>
              </el-input>
            </div>

            <el-button
              type="primary"
              size="large"
              @click="handleSearch"
              :loading="searchLoading"
              :disabled="!searchText.trim()"
              class="search-btn ta-touch-btn"
            >
              {{ searchActionLabel }}
            </el-button>
          </div>
        </div>
      </el-card>
    </div>

    <!-- 智能搜索：行业候选 -->
    <div v-if="searchMode === 'industry_candidates'" class="result-section ta-section">
      <el-card class="result-card ta-card" shadow="hover">
        <template #header>
          <div class="card-header">
            <div class="candidate-header">
              <span>以下是根据您的需求推荐的行业板块</span>
              <el-tag v-if="resolvedNormalizedQuery" size="small" type="info">{{
                resolvedNormalizedQuery
              }}</el-tag>
            </div>
          </div>
        </template>
        <div class="candidate-list">
          <div
            v-for="candidate in industryCandidates"
            :key="candidate.industry"
            class="candidate-item"
            @click="handleIndustrySelect(candidate)"
          >
            <div class="candidate-main">
              <div class="candidate-title-row">
                <span class="candidate-title">{{ candidate.industry }}</span>
                <el-tag size="small" type="success">{{ Math.round(candidate.confidence * 100) }}%</el-tag>
              </div>
              <p class="candidate-reason">{{ candidate.reason }}</p>
              <div class="candidate-meta">
                <el-tag size="small" type="info">{{ candidate.ai_concept }}</el-tag>
                <el-tag
                  v-for="concept in candidate.source_concepts"
                  :key="`${candidate.industry}-${concept}`"
                  size="small"
                  effect="plain"
                >
                  {{ concept }}
                </el-tag>
              </div>
            </div>
          </div>
        </div>
        <el-empty v-if="!industryCandidates.length && !searchLoading" description="未找到推荐行业" />
      </el-card>
    </div>

    <!-- 行业股票列表 -->
    <div v-if="searchMode === 'industry_stock_list'" class="result-section ta-section">
      <el-card class="result-card ta-card" shadow="hover">
        <template #header>
          <div class="industry-stock-header">
            <div class="industry-stock-header-left">
              <span>行业股票列表</span>
              <el-tag v-if="selectedIndustry" size="small" type="primary">{{ selectedIndustry }}</el-tag>
              <span class="stock-total-text">共 {{ industryStockTotal }} 只</span>
            </div>
            <div class="industry-stock-header-actions">
              <el-button
                v-if="searchKind === 'ai'"
                size="small"
                plain
                @click="goBackToCandidates"
                :disabled="!industryCandidates.length"
              >
                返回行业候选
              </el-button>
            </div>
          </div>
        </template>

        <el-table :data="industryStocks" stripe class="industry-stock-table">
          <el-table-column prop="stock_name" label="股票" min-width="160">
            <template #default="{ row }">
              <div class="industry-stock-name-cell">
                <span class="stock-name">{{ row.stock_name }}</span>
                <span class="stock-code">{{ row.stock_code }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="trade_date" label="时间" min-width="110" />
          <el-table-column prop="price" label="价格" min-width="100">
            <template #default="{ row }">{{ formatNumber(row.price, 2) }}</template>
          </el-table-column>
          <el-table-column prop="change_percent" label="涨跌幅" min-width="100">
            <template #default="{ row }">
              <span :class="priceClass(row.change_percent)">{{ formatPercent(row.change_percent) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="total_mv" label="市值(亿元)" min-width="120">
            <template #default="{ row }">{{ formatNumber(row.total_mv, 2) }}</template>
          </el-table-column>
          <el-table-column prop="pe" label="PE" min-width="90">
            <template #default="{ row }">{{ formatNumber(row.pe, 2) }}</template>
          </el-table-column>
          <el-table-column prop="industry" label="行业" min-width="120" />
          <el-table-column label="操作" min-width="220" fixed="right">
            <template #default="{ row }">
              <div class="industry-stock-actions">
                <el-button size="small" type="primary" @click="handleAnalyzeFromList(row)">
                  智能投研
                </el-button>
                <el-button
                  size="small"
                  plain
                  :disabled="!!row.is_favorite || addingFavorites.has(row.stock_code)"
                  @click="handleAddFavorite(row)"
                >
                  {{ row.is_favorite ? '已自选' : addingFavorites.has(row.stock_code) ? '添加中' : '加自选' }}
                </el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>

        <el-empty v-if="!industryStocks.length && !searchLoading" description="该行业暂无可展示股票" />
        <div v-if="industryStockTotal > industryStockPageSize" class="industry-stock-pagination">
          <el-pagination
            background
            layout="prev, pager, next"
            :total="industryStockTotal"
            :page-size="industryStockPageSize"
            :current-page="industryStockPage"
            @current-change="handleIndustryStockPageChange"
          />
        </div>
      </el-card>
    </div>

    <!-- 选中股票后的分析配置区 -->
    <div v-if="selectedStock" class="analysis-section ta-section">
      <div v-if="searchMode === 'stock_analysis' && selectedIndustry" class="analysis-toolbar">
        <el-button plain @click="handleBackToIndustryList">返回股票列表</el-button>
        <span class="analysis-toolbar-hint">继续在 {{ selectedIndustry }} 行业中切换股票</span>
      </div>
      <div v-if="isAdmin" class="analysis-sync-toolbar">
        <div class="analysis-sync-toolbar__meta">
          <span class="analysis-sync-toolbar__title">历史K线维护</span>
          <span class="analysis-sync-toolbar__hint">
            对当前股票执行 Tushare 历史日线全覆盖刷新，用于修复异常K线数据
          </span>
        </div>
        <el-button
          plain
          type="danger"
          :loading="historicalRefreshLoading"
          @click="handleHistoricalFullRefresh"
        >
          <el-icon><RefreshRight /></el-icon>
          重新拉取历史K线
        </el-button>
      </div>

      <!-- ========== 多维画像 ========== -->
      <StockProfilePanel
        :profile="profileData"
        :loading="profileLoading"
        :weights="userWeights"
        :default-weights="profileData?.composite?.weights ?? defaultWeights"
        :theory-weights="theoryWeights"
        :default-theory-weights="defaultTheoryWeights"
        :theory-scores="profileData?.technical?.theory_scores ?? {}"
        :save-status="researchPreferencesSaveStatus"
        :display-score="recalculatedScore"
        :recalculated-recommendation="recalculatedRecommendation"
        :dimension-scores="dimensionScores"
        :kline-data="klineData"
        :kline-dates="klineDates"
        :volume-data="volumeData"
        :adj-type="adjType"
        @update:weights="handleDimensionWeightsUpdate"
        @update:theory-weights="handleTheoryWeightsUpdate"
        @update:adj-type="onAdjTypeChange"
      />

      <!-- ========== 1. 多智能体分析 ========== -->
      <el-card class="config-card ta-card" shadow="hover">
        <template #header>
          <div
            class="config-card-header config-card-header--interactive"
            @click="multiAgentExpanded = !multiAgentExpanded"
          >
            <div class="config-card-title">
              <el-icon><DataAnalysis /></el-icon>
              <span>多智能体分析</span>
              <el-tag size="small" type="primary">综合</el-tag>
            </div>
            <div class="config-card-header-actions" @click.stop>
              <div class="header-model-picker">
                <span class="header-model-label">决策模型</span>
                <DeepModelSelector
                  v-model="multiAgentConfig.model"
                  :available-models="availableModels"
                  size="small"
                  width="220px"
                />
              </div>
              <button
                type="button"
                class="header-expand-button"
                :aria-label="multiAgentExpanded ? '收起多智能体分析配置' : '展开多智能体分析配置'"
                @click.stop="multiAgentExpanded = !multiAgentExpanded"
              >
                <el-icon class="expand-icon" :class="{ rotated: multiAgentExpanded }"
                  ><ArrowDown
                /></el-icon>
              </button>
            </div>
          </div>
        </template>

        <el-collapse-transition>
          <div v-show="multiAgentExpanded" class="multi-agent-panel">
            <div class="multi-agent-grid">
              <section class="multi-agent-block multi-agent-block--team">
                <div class="block-heading">
                  <label class="form-label">AI分析师团队</label>
                  <el-tooltip content="新闻维度会按数据可用性自动启停" placement="top">
                    <el-icon class="help-icon"><InfoFilled /></el-icon>
                  </el-tooltip>
                </div>
                <div class="analyst-auto-grid analyst-auto-grid--compact">
                  <el-tooltip
                    v-for="analyst in visibleAnalysts"
                    :key="analyst.id"
                    :content="analyst.description"
                    placement="top"
                  >
                    <div class="analyst-auto-item">
                      <span class="analyst-auto-name">{{ analyst.name }}</span>
                      <el-tag size="small" type="success" effect="plain">自动调度</el-tag>
                    </div>
                  </el-tooltip>
                </div>
                <p class="field-hint">
                  默认协同运行市场、基本面、新闻 3
                  位分析师。新闻分析依赖相关新闻数据，对应数据不足时会自动跳过该分析师。
                </p>
              </section>

              <section class="multi-agent-block multi-agent-block--action">
                <div class="block-heading">
                  <label class="form-label">本次分析会做什么</label>
                </div>
                <div class="execution-brief">
                  <div class="execution-brief-item">
                    <span class="execution-brief-label">多维研判</span>
                    <strong>综合市场、基本面与新闻信息，交叉验证当前机会与风险。</strong>
                  </div>
                  <div class="execution-brief-item">
                    <span class="execution-brief-label">深度结论</span>
                    <strong>输出更完整的投资判断、关键依据与风险提示，帮助你更快形成决策。</strong>
                  </div>
                </div>
                <el-button
                  class="launch-button"
                  type="primary"
                  size="large"
                  :loading="multiAgentLoading"
                  :disabled="!!runningTask"
                  @click="triggerMultiAgent"
                >
                  <el-icon><TrendCharts /></el-icon>
                  发起AI深度投研
                </el-button>
              </section>
            </div>
          </div>
        </el-collapse-transition>
      </el-card>

      <!-- 分析进度 -->
      <div v-if="runningTask" ref="progressCardRef" class="progress-section ta-section">
        <el-card class="progress-card ta-card" shadow="hover">
          <div class="progress-header">
            <span>
              <el-icon v-if="runningTask.status === 'completed'" class="completed-icon"
                ><CircleCheck
              /></el-icon>
              <el-icon v-else class="rotating-icon"><Loading /></el-icon>
              <strong>{{ runningTask.stock_name || runningTask.stock_code }}</strong>
              · {{ runningTask.analysis_type === 'technical' ? '技术分析' : '多智能体分析' }}
              <el-tag
                v-if="runningTask.status === 'completed'"
                type="success"
                size="small"
                style="margin-left: 6px"
                >已完成</el-tag
              >
              <el-tag
                v-else-if="runningTask.status === 'failed'"
                type="danger"
                size="small"
                style="margin-left: 6px"
                >失败</el-tag
              >
              <el-tag v-else type="primary" size="small" style="margin-left: 6px">进行中</el-tag>
            </span>
            <div class="progress-actions">
              <el-button
                v-if="runningTask.status === 'completed'"
                size="small"
                type="primary"
                @click="viewCurrentResult"
              >
                <el-icon><Document /></el-icon>
                查看报告
              </el-button>
              <el-button
                v-if="isActiveStatus(runningTask.status)"
                size="small"
                type="danger"
                plain
                @click="handleStop(runningTask.task_id)"
              >
                <el-icon><Close /></el-icon>
                停止
              </el-button>
              <el-button
                v-if="runningTask.status === 'completed' || runningTask.status === 'failed'"
                size="small"
                plain
                @click="runningTask = null"
                >关闭</el-button
              >
            </div>
          </div>
          <el-progress :percentage="runningTask.progress || 0" :status="progressStatus" />

          <!-- 当前步骤 -->
          <div v-if="runningTask.current_step" class="current-step-text">
            <el-icon class="is-loading" v-if="isActiveStatus(runningTask.status)"
              ><Loading
            /></el-icon>
            <span>{{ runningTask.current_step }}</span>
          </div>
          <p v-else-if="runningTask.message" class="progress-message">{{ runningTask.message }}</p>

          <!-- 剩余时间估算 -->
          <p
            v-if="runningTask.remaining_time > 0 && isActiveStatus(runningTask.status)"
            class="time-estimate"
          >
            <el-icon><Clock /></el-icon>
            预计剩余 {{ formatTime(runningTask.remaining_time) }}
            <span class="time-total"
              >（总计约 {{ formatTime(runningTask.estimated_total_time || 0) }}）</span
            >
          </p>

          <!-- 步骤时间线 -->
          <div v-if="runningTask.steps?.length" class="steps-timeline">
            <div class="steps-toggle" @click="showSteps = !showSteps">
              <span>分析步骤 ({{ completedStepCount }}/{{ runningTask.steps.length }})</span>
              <el-icon :class="{ rotated: !showSteps }"><ArrowDown /></el-icon>
            </div>
            <el-collapse-transition>
              <div v-show="showSteps" class="steps-list">
                <div
                  v-for="step in runningTask.steps"
                  :key="step.name"
                  :class="['step-item', `step-${step.status}`]"
                >
                  <div class="step-icon">
                    <el-icon v-if="step.status === 'completed'" class="step-done"
                      ><Check
                    /></el-icon>
                    <el-icon v-else-if="step.status === 'current'" class="is-loading step-running"
                      ><Loading
                    /></el-icon>
                    <el-icon v-else-if="step.status === 'failed'" class="step-failed"
                      ><Close
                    /></el-icon>
                    <el-icon v-else class="step-pending"><Clock /></el-icon>
                  </div>
                  <div class="step-body">
                    <div class="step-name">{{ step.description || step.name }}</div>
                    <el-progress
                      v-if="step.status === 'current'"
                      :percentage="step.progress_percentage || 0"
                      :stroke-width="3"
                      :show-text="false"
                    />
                  </div>
                </div>
              </div>
            </el-collapse-transition>
          </div>
        </el-card>
      </div>
    </div>

    <!-- 投研报告浮动按钮 -->
    <div
      ref="reportFloatBtnRef"
      class="report-float-btn"
      :class="{ 'has-active': activeTaskCount > 0 }"
      :style="{ top: `${reportFloatTop}px` }"
      @pointerdown="onReportFloatPointerDown"
      @click="handleReportFloatClick"
    >
      <el-badge :value="activeTaskCount" :hidden="!activeTaskCount" :max="9">
        <el-icon :size="22"><Document /></el-icon>
      </el-badge>
      <span class="float-btn-label">报告</span>
    </div>

    <!-- 投研报告抽屉 -->
    <el-drawer
      v-model="taskDrawerVisible"
      direction="rtl"
      size="420px"
      :close-on-click-modal="true"
    >
      <template #header>
        <span>投研报告</span>
        <span v-if="allTasks.length" class="drawer-task-count"
          >{{ allTasks.length }} 个任务<template v-if="activeTaskCount > 0">
            · {{ activeTaskCount }} 个运行中</template
          ></span
        >
      </template>
      <div v-if="allTasks.length" class="task-list-drawer">
        <div
          v-for="task in allTasks"
          :key="task.task_id"
          :class="['task-item-drawer', { 'tracked-task': runningTask?.task_id === task.task_id }]"
          @click="onDrawerTaskClick(task)"
        >
          <div class="task-item-top">
            <div class="task-item-header">
              <span class="task-stock-name">{{ task.stock_name || task.stock_code }}</span>
              <span class="task-stock-code">{{ task.stock_code }}</span>
            </div>
            <el-tag :type="statusTag(task.status)" size="small">{{
              statusLabel(task.status)
            }}</el-tag>
          </div>
          <div class="task-item-meta">
            <span>{{ task.analysis_type === 'technical' ? '技术分析' : '多智能体分析' }}</span>
          </div>
          <div v-if="isActiveStatus(task.status)" class="task-item-progress">
            <el-progress :percentage="task.progress || 0" :stroke-width="6" :show-text="true" />
            <p v-if="task.current_step" class="task-step-text">
              <el-icon class="is-loading"><Loading /></el-icon>
              {{ task.current_step }}
            </p>
            <p v-else-if="task.message" class="task-message">{{ task.message }}</p>
          </div>
          <div class="task-item-actions" @click.stop>
            <el-button
              v-if="task.status === 'completed'"
              size="small"
              type="primary"
              @click.stop="viewResult(task)"
              >查看报告</el-button
            >
            <el-button
              v-if="isActiveStatus(task.status) && !isTerminalStatus(task.status)"
              size="small"
              type="danger"
              @click.stop="handleStop(task.task_id)"
              >停止</el-button
            >
            <el-button
              v-if="isTerminalStatus(task.status)"
              size="small"
              type="danger"
              plain
              :loading="deletingTaskIds.includes(task.task_id)"
              :disabled="deletingTaskIds.includes(task.task_id)"
              @click.stop="handleDelete(task.task_id)"
              >删除</el-button
            >
          </div>
        </div>
      </div>
      <el-empty v-else description="暂无投研报告" :image-size="80" />
    </el-drawer>

    <!-- 报告弹窗 -->
    <ReportViewer
      :visible="reportVisible"
      :report-data="reportData"
      :title="reportTitle"
      @close="handleReportClose"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Search,
  ChatDotRound,
  TrendCharts,
  DataAnalysis,
  Document,
  Sort,
  RefreshRight,
  ArrowDown,
  InfoFilled,
  Loading,
  Close,
  Check,
  CircleCheck,
  Clock
} from '@element-plus/icons-vue'
import DeepModelSelector from '@/components/DeepModelSelector.vue'
import {
  quickScan,
  resolveResearchSearch,
  getResearchIndustryStocks,
  submitDeepAnalysis,
  getTasks,
  stopTask
} from '@/api/engine'
import { analysisApi } from '@/api/analysis'
import { favoritesApi } from '@/api/favorites'
import { configApi } from '@/api/config'
import { stockSyncApi } from '@/api/stockSync'
import { ANALYSTS, convertAnalystNamesToIds } from '@/constants/analysts'
import type { ResearchAssistantPreferences } from '@/types/auth'
import type {
  UnifiedStockProfile,
  StockBasicInfo,
  AnalysisTask,
  IndustryCandidate,
  IndustryStockItem
} from '@/types/engine'
import { useAuthStore } from '@/stores/auth'
import ReportViewer from './ReportViewer.vue'
import StockProfilePanel from './components/StockProfilePanel.vue'
import { useCompositeScore } from '@/composables/useCompositeScore'
import { useKlineData } from '@/composables/useKlineData'

const route = useRoute()
const authStore = useAuthStore()
const isAdmin = computed(() => authStore.isAdmin)

// ==================== 搜索 ====================
const searchKind = ref<'exact' | 'ai'>('exact')
const searchText = ref('')
const searchLoading = ref(false)
const searchMode = ref<'search' | 'industry_candidates' | 'industry_stock_list' | 'stock_analysis'>('search')
const resolvedNormalizedQuery = ref('')
const industryCandidates = ref<IndustryCandidate[]>([])
const selectedIndustry = ref('')
const industryStocks = ref<IndustryStockItem[]>([])
const industryStockPage = ref(1)
const industryStockPageSize = ref(20)
const industryStockTotal = ref(0)
const addingFavorites = ref<Set<string>>(new Set())
const selectedStock = ref<StockBasicInfo | null>(null)

const isStockCode = (text: string) => /^\d{6}$/.test(text.trim())
const searchPlaceholder = computed(() =>
  searchKind.value === 'exact'
    ? '输入股票代码（如 000001）或标准行业名（如 半导体、软件服务）'
    : '输入一段话描述（如 AI、机器人、算力、马斯克、受政策利好的行业等）'
)
const searchActionLabel = computed(() => (searchKind.value === 'exact' ? '搜索' : 'AI搜索'))

const resetSearchFlow = () => {
  searchMode.value = 'search'
  resolvedNormalizedQuery.value = ''
  industryCandidates.value = []
  selectedIndustry.value = ''
  industryStocks.value = []
  industryStockPage.value = 1
  industryStockTotal.value = 0
}

const toggleSearchKind = () => {
  searchKind.value = searchKind.value === 'exact' ? 'ai' : 'exact'
}

const openStockAnalysis = async (stock: StockBasicInfo) => {
  selectedStock.value = stock
  profileData.value = null
  runningTask.value = null
  searchMode.value = 'stock_analysis'
  await triggerProfile()
}

const handleSearch = async () => {
  const text = searchText.value.trim()
  if (!text) return
  searchLoading.value = true
  selectedStock.value = null
  profileData.value = null
  runningTask.value = null
  resetSearchFlow()

  try {
    if (searchKind.value === 'exact') {
      if (isStockCode(text)) {
        await openStockAnalysis({ stock_code: text, stock_name: '', industry: '' })
      } else {
        await loadIndustryStocks(text, 1)
        if (!industryStockTotal.value) {
          resetSearchFlow()
          ElMessage.info('未找到该标准行业，可切换到 AI 搜索试试')
        }
      }
    } else {
      const res = await resolveResearchSearch({ query: text, max_candidates: 6 })
      const type = (res as any)?.type
      if (type === 'stock_code' && (res as any)?.stock_code) {
        await openStockAnalysis({
          stock_code: (res as any).stock_code,
          stock_name: '',
          industry: ''
        })
      } else {
        resolvedNormalizedQuery.value = (res as any)?.normalized_query || text
        industryCandidates.value = (res as any)?.candidates || []
        searchMode.value = 'industry_candidates'
      }
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '搜索失败')
  } finally {
    searchLoading.value = false
  }
}

const loadIndustryStocks = async (industry: string, page = 1) => {
  searchLoading.value = true
  try {
    const res = await getResearchIndustryStocks({
      industry,
      page,
      page_size: industryStockPageSize.value
    })
    selectedIndustry.value = industry
    industryStocks.value = (res as any)?.items || []
    industryStockTotal.value = (res as any)?.total || 0
    industryStockPage.value = (res as any)?.page || page
    searchMode.value = 'industry_stock_list'
  } finally {
    searchLoading.value = false
  }
}

const handleIndustrySelect = async (candidate: IndustryCandidate) => {
  await loadIndustryStocks(candidate.industry, 1)
}

const handleIndustryStockPageChange = async (page: number) => {
  if (!selectedIndustry.value) return
  await loadIndustryStocks(selectedIndustry.value, page)
}

const handleAnalyzeFromList = async (stock: IndustryStockItem) => {
  await openStockAnalysis({
    stock_code: stock.stock_code,
    stock_name: stock.stock_name,
    industry: stock.industry
  })
}

const handleBackToIndustryList = () => {
  if (!selectedIndustry.value) return
  selectedStock.value = null
  profileData.value = null
  runningTask.value = null
  searchMode.value = 'industry_stock_list'
}

const goBackToCandidates = () => {
  searchMode.value = 'industry_candidates'
}

const handleAddFavorite = async (stock: IndustryStockItem) => {
  if (addingFavorites.value.has(stock.stock_code) || stock.is_favorite) return
  addingFavorites.value.add(stock.stock_code)
  try {
    await favoritesApi.add({
      stock_code: stock.stock_code,
      stock_name: stock.stock_name,
      market: stock.market || 'A股'
    })
    stock.is_favorite = true
    ElMessage.success(`已添加 ${stock.stock_name} 到自选`)
  } catch (e: any) {
    ElMessage.error(e?.message || '添加自选失败')
  } finally {
    addingFavorites.value.delete(stock.stock_code)
  }
}

// ==================== 可用模型 ====================
const availableModels = ref<any[]>([])

const loadModels = async () => {
  try {
    const llmConfigs = await configApi.getLLMConfigs()
    availableModels.value = (llmConfigs || []).filter((c: any) => c.enabled)
  } catch {
    availableModels.value = []
  }
}

// ==================== 展开状态 ====================
const multiAgentExpanded = ref(true)
const visibleAnalysts = ANALYSTS.filter(analyst => analyst.id !== 'social')
const allAnalystNames = visibleAnalysts.map(analyst => analyst.name)

// ==================== 1. 多智能体分析配置 ====================
const multiAgentConfig = reactive({
  model: ''
})

const multiAgentLoading = ref(false)

const initDefaultModels = async () => {
  try {
    const defaultModels = await configApi.getDefaultModels()
    // 优先使用系统默认
    if (defaultModels.default_scheduled_task_model) {
      const found = availableModels.value.find(
        (m: any) => m.model_name === defaultModels.default_scheduled_task_model
      )
      if (found) {
        multiAgentConfig.model = `${found.provider}::${found.model_name}`
        return
      }
    }
    // 没有系统默认，用第一个可用模型
    if (availableModels.value.length > 0) {
      const first = availableModels.value[0] as any
      multiAgentConfig.model = `${first.provider}::${first.model_name}`
    }
  } catch {
    if (availableModels.value.length > 0) {
      const first = availableModels.value[0] as any
      multiAgentConfig.model = `${first.provider}::${first.model_name}`
    }
  }
}

const triggerMultiAgent = async () => {
  if (!selectedStock.value) return
  multiAgentLoading.value = true
  try {
    const modelParsed = multiAgentConfig.model.split('::')

    const res = await submitDeepAnalysis({
      stock_code: selectedStock.value.stock_code,
      parameters: {
        market_type: 'a_shares',
        analysis_date: new Date().toISOString().split('T')[0],
        research_depth: '标准',
        selected_analysts: convertAnalystNamesToIds(allAnalystNames),
        model: modelParsed[1] || multiAgentConfig.model
      }
    })
    const taskId = (res as any)?.task_id
    if (taskId) {
      runningTask.value = {
        task_id: taskId,
        stock_code: selectedStock.value.stock_code,
        stock_name: selectedStock.value.stock_name || selectedStock.value.stock_code,
        analysis_type: 'multi_agent',
        status: 'queued',
        progress: 0,
        message: '任务已提交，等待开始...'
      }
      searchMode.value = 'stock_analysis'
      ElMessage.success('多智能体分析任务已提交')
      loadTasks()
      startPolling(taskId)
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '提交失败')
  } finally {
    multiAgentLoading.value = false
  }
}

// ==================== 3. 多维画像 ====================
const profileLoading = ref(false)
const profileData = ref<UnifiedStockProfile | null>(null)
const historicalRefreshLoading = ref(false)

const triggerProfile = async () => {
  if (!selectedStock.value) return
  profileLoading.value = true
  profileData.value = null
  try {
    const stockCode = selectedStock.value.stock_code
    const [res] = await Promise.all([quickScan(stockCode), loadKlineData(stockCode, adjType.value)])
    profileData.value = res as any
  } catch (e: any) {
    ElMessage.error(e?.message || '获取画像失败')
  } finally {
    profileLoading.value = false
  }
}

const handleHistoricalFullRefresh = async () => {
  if (!selectedStock.value || historicalRefreshLoading.value) return

  const symbol = selectedStock.value.stock_code
  try {
    await ElMessageBox.confirm(
      `确定要重新拉取 ${symbol} 的全部历史K线并覆盖更新吗？该任务会在后台运行。`,
      '历史K线全覆盖刷新',
      {
        confirmButtonText: '开始刷新',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
  } catch {
    return
  }

  historicalRefreshLoading.value = true
  try {
    await stockSyncApi.historicalFullRefresh({ symbol })
    ElMessage.success(`${symbol} 历史K线全覆盖刷新任务已启动`)
  } catch (e: any) {
    ElMessage.error(e?.message || '启动历史K线全覆盖刷新失败')
  } finally {
    historicalRefreshLoading.value = false
  }
}

const formatNumber = (value?: number | null, digits = 2) => {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '--'
  return Number(value).toFixed(digits)
}

const formatPercent = (value?: number | null) => {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '--'
  const num = Number(value)
  return `${num > 0 ? '+' : ''}${num.toFixed(2)}%`
}

const priceClass = (value?: number | null) => {
  const num = Number(value)
  if (Number.isNaN(num) || value === null || value === undefined) return ''
  if (num > 0) return 'price-up'
  if (num < 0) return 'price-down'
  return ''
}

const defaultWeights = { fundamental: 0.5, technical: 0.5 }
const savedResearchAssistantPreferences = computed<ResearchAssistantPreferences | null>(() => {
  return authStore.user?.preferences?.research_assistant_preferences ?? null
})
const {
  userWeights,
  theoryWeights,
  defaultTheoryWeights,
  recalculatedScore,
  recalculatedRecommendation,
  dimensionScores
} = useCompositeScore(profileData, savedResearchAssistantPreferences)

const { klineData, klineDates, volumeData, loadKlineData } = useKlineData()
const adjType = ref<'none' | 'qfq' | 'hfq'>('qfq')

let researchPreferencesSaveTimer: ReturnType<typeof setTimeout> | null = null
let researchPreferencesSavedHintTimer: ReturnType<typeof setTimeout> | null = null
const researchPreferencesSaveStatus = ref<'idle' | 'saving' | 'saved' | 'error'>('idle')

const buildResearchAssistantPreferences = (): ResearchAssistantPreferences => ({
  dimension_weights: { ...userWeights.value },
  theory_weights: { ...theoryWeights.value }
})

const persistResearchAssistantPreferences = async () => {
  if (!authStore.user) return

  const nextPreferences = buildResearchAssistantPreferences()
  const currentPreferences = authStore.user.preferences?.research_assistant_preferences

  if (JSON.stringify(currentPreferences || null) === JSON.stringify(nextPreferences)) {
    return
  }

  try {
    researchPreferencesSaveStatus.value = 'saving'
    const success = await authStore.updateUserInfo(
      {
        preferences: {
          research_assistant_preferences: nextPreferences
        }
      } as any,
      { silentSuccess: true }
    )

    if (success && authStore.user) {
      researchPreferencesSaveStatus.value = 'saved'
      if (researchPreferencesSavedHintTimer) {
        clearTimeout(researchPreferencesSavedHintTimer)
      }
      researchPreferencesSavedHintTimer = setTimeout(() => {
        researchPreferencesSavedHintTimer = null
        researchPreferencesSaveStatus.value = 'idle'
      }, 2000)
    }
  } catch (error: any) {
    researchPreferencesSaveStatus.value = 'error'
    ElMessage.error(error?.message || '保存分析权重失败')
  }
}

const scheduleResearchAssistantPreferencesSave = () => {
  if (!authStore.user) return

  if (researchPreferencesSaveTimer) {
    clearTimeout(researchPreferencesSaveTimer)
  }

  researchPreferencesSaveTimer = setTimeout(() => {
    researchPreferencesSaveTimer = null
    void persistResearchAssistantPreferences()
  }, 800)
}

const handleDimensionWeightsUpdate = (weights: Record<string, number>) => {
  userWeights.value = weights
  scheduleResearchAssistantPreferencesSave()
}

const handleTheoryWeightsUpdate = (weights: Record<string, number>) => {
  theoryWeights.value = weights
  scheduleResearchAssistantPreferencesSave()
}

const onAdjTypeChange = (val: 'none' | 'qfq' | 'hfq') => {
  adjType.value = val
  // 重新加载K线数据（使用新的复权类型）
  if (selectedStock.value?.stock_code) {
    loadKlineData(selectedStock.value.stock_code, val)
  }
}

// ==================== 任务管理 ====================
const tasks = ref<AnalysisTask[]>([])
const runningTask = ref<AnalysisTask | null>(null)
const deletingTaskIds = ref<string[]>([])
const showSteps = ref(true)
const taskDrawerVisible = ref(false)
const progressCardRef = ref<HTMLElement | null>(null)
const reportFloatBtnRef = ref<HTMLElement | null>(null)
const REPORT_FLOAT_TOP_STORAGE_KEY = 'research-assistant-report-float-top'
const reportFloatTop = ref(0)
const reportFloatDragState = reactive({
  pointerId: -1,
  startY: 0,
  startTop: 0,
  moved: false,
  suppressClick: false
})

const clampReportFloatTop = (top: number) => {
  const buttonHeight = reportFloatBtnRef.value?.offsetHeight || 52
  const margin = 16
  const maxTop = Math.max(margin, window.innerHeight - buttonHeight - margin)
  return Math.min(Math.max(top, margin), maxTop)
}

const syncReportFloatTop = (top?: number) => {
  const nextTop = typeof top === 'number' ? top : window.innerHeight * 0.382
  reportFloatTop.value = clampReportFloatTop(nextTop)
}

const loadReportFloatTop = () => {
  const raw = window.localStorage.getItem(REPORT_FLOAT_TOP_STORAGE_KEY)
  if (!raw) {
    syncReportFloatTop()
    return
  }
  const parsed = Number(raw)
  if (Number.isFinite(parsed)) {
    syncReportFloatTop(parsed)
    return
  }
  syncReportFloatTop()
}

const persistReportFloatTop = () => {
  window.localStorage.setItem(REPORT_FLOAT_TOP_STORAGE_KEY, String(reportFloatTop.value))
}

const onWindowResize = () => {
  syncReportFloatTop(reportFloatTop.value)
  persistReportFloatTop()
}

const onReportFloatPointerMove = (event: PointerEvent) => {
  if (reportFloatDragState.pointerId !== event.pointerId) return
  const nextTop = reportFloatDragState.startTop + (event.clientY - reportFloatDragState.startY)
  if (Math.abs(event.clientY - reportFloatDragState.startY) > 4) {
    reportFloatDragState.moved = true
  }
  reportFloatTop.value = clampReportFloatTop(nextTop)
}

const resetReportFloatDrag = () => {
  reportFloatDragState.pointerId = -1
  reportFloatDragState.startY = 0
  reportFloatDragState.startTop = 0
  reportFloatDragState.moved = false
}

const onReportFloatPointerUp = (event: PointerEvent) => {
  if (reportFloatDragState.pointerId !== event.pointerId) return
  reportFloatBtnRef.value?.releasePointerCapture?.(event.pointerId)
  window.removeEventListener('pointermove', onReportFloatPointerMove)
  window.removeEventListener('pointerup', onReportFloatPointerUp)
  window.removeEventListener('pointercancel', onReportFloatPointerUp)
  reportFloatDragState.pointerId = -1
  reportFloatDragState.startY = 0
  reportFloatDragState.startTop = 0
  reportFloatDragState.suppressClick = reportFloatDragState.moved
  persistReportFloatTop()
}

const onReportFloatPointerDown = (event: PointerEvent) => {
  reportFloatDragState.pointerId = event.pointerId
  reportFloatDragState.startY = event.clientY
  reportFloatDragState.startTop = reportFloatTop.value
  reportFloatDragState.moved = false
  reportFloatBtnRef.value?.setPointerCapture?.(event.pointerId)
  window.addEventListener('pointermove', onReportFloatPointerMove)
  window.addEventListener('pointerup', onReportFloatPointerUp)
  window.addEventListener('pointercancel', onReportFloatPointerUp)
}

const handleReportFloatClick = () => {
  const moved = reportFloatDragState.suppressClick || reportFloatDragState.moved
  reportFloatDragState.suppressClick = false
  resetReportFloatDrag()
  if (moved) return
  taskDrawerVisible.value = true
}

const isActiveStatus = (status: string) =>
  status === 'running' || status === 'processing' || status === 'queued' || status === 'pending'
const isTerminalStatus = (status: string) =>
  status === 'completed' || status === 'failed' || status === 'cancelled'

const activeTaskCount = computed(() => tasks.value.filter(t => isActiveStatus(t.status)).length)

const completedStepCount = computed(() => {
  if (!runningTask.value?.steps) return 0
  return runningTask.value.steps.filter(s => s.status === 'completed').length
})

const allTasks = computed(() => {
  if (!runningTask.value) return tasks.value
  // 如果 runningTask 不在 tasks 列表中，添加到前面
  const exists = tasks.value.some(t => t.task_id === runningTask.value!.task_id)
  if (exists) return tasks.value
  return [runningTask.value as any, ...tasks.value]
})

let pollTimer: ReturnType<typeof setInterval> | null = null

const startPolling = (taskId: string) => {
  if (pollTimer) clearInterval(pollTimer)
  // 立即查询一次，避免等 2 秒才显示进展
  loadTasks().then(() => {
    const task = tasks.value.find(t => t.task_id === taskId)
    if (task) runningTask.value = task
  })
  pollTimer = setInterval(async () => {
    try {
      await loadTasks()
      const task = tasks.value.find(t => t.task_id === taskId)
      if (task) {
        runningTask.value = task
        if (
          task.status === 'completed' ||
          task.status === 'failed' ||
          task.status === 'cancelled'
        ) {
          if (pollTimer) clearInterval(pollTimer)
          pollTimer = null
          if (task.status === 'completed') {
            ElMessage.success('分析完成，点击"查看报告"查看结果')
            taskDrawerVisible.value = true
          } else if (task.status === 'failed') {
            ElMessage.error('分析失败')
          }
        }
      }
    } catch {
      /* ignore poll errors */
    }
  }, 2000)
}

const loadTasks = async () => {
  try {
    const res = await getTasks()
    tasks.value = ((res as any)?.tasks || []).map((task: any) => {
      return {
        ...task,
        stock_code: task?.stock_code || '',
        stock_name: task?.stock_name || task?.stock_code || '',
        analysis_type: task?.analysis_type || 'multi_agent'
      }
    })
    if (runningTask.value && !tasks.value.some(t => t.task_id === runningTask.value?.task_id)) {
      runningTask.value = null
    }
    if (currentReportTaskId.value && !tasks.value.some(t => t.task_id === currentReportTaskId.value)) {
      reportVisible.value = false
      reportData.value = null
      reportTitle.value = ''
      currentReportTaskId.value = ''
    }
  } catch (e) {
    console.error('loadTasks failed:', e)
  }
}

const handleStop = async (taskId: string) => {
  try {
    const res = await stopTask(taskId)
    if (!(res as any)?.success) {
      throw new Error((res as any)?.message || '停止失败')
    }
    ElMessage.success('任务已停止')
    if (runningTask.value?.task_id === taskId) {
      runningTask.value = { ...runningTask.value, status: 'cancelled' }
    }
    loadTasks()
  } catch (e: any) {
    ElMessage.error(e?.message || '停止失败')
  }
}

const handleDelete = async (taskId: string) => {
  if (deletingTaskIds.value.includes(taskId)) return

  try {
    await ElMessageBox.confirm('确定要删除该任务吗？', '确认')
    deletingTaskIds.value = [...deletingTaskIds.value, taskId]
    await analysisApi.deleteTask(taskId)
    ElMessage.success('任务已删除')
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
    tasks.value = tasks.value.filter(t => t.task_id !== taskId)
    if (runningTask.value?.task_id === taskId) runningTask.value = null
    if (currentReportTaskId.value === taskId) {
      reportVisible.value = false
      reportData.value = null
      reportTitle.value = ''
      currentReportTaskId.value = ''
    }
    await loadTasks()
  } catch {
    /* cancelled */
  } finally {
    deletingTaskIds.value = deletingTaskIds.value.filter(id => id !== taskId)
  }
}

// ==================== 报告弹窗 ====================
const reportVisible = ref(false)
const reportTitle = ref('')
const reportData = ref<any>(null)
const reportLoading = ref(false)
const currentReportTaskId = ref('')

const onDrawerTaskClick = (task: AnalysisTask) => {
  if (task.status === 'completed') {
    viewResult(task)
  } else if (isActiveStatus(task.status)) {
    runningTask.value = task
    showSteps.value = true
    startPolling(task.task_id)
    // 关闭抽屉让用户看到主界面的进度卡片
    taskDrawerVisible.value = false
    // 滚动到进度卡片
    nextTick(() => {
      progressCardRef.value?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    })
  }
}

const viewResult = async (task: AnalysisTask) => {
  const fallbackCode = task.stock_code || ''
  const fallbackName = task.stock_name || fallbackCode
  currentReportTaskId.value = task.task_id
  reportTitle.value = `${fallbackName} - ${task.analysis_type === 'technical' ? '技术分析' : '多智能体分析'}`
  reportLoading.value = true
  reportData.value = null
  taskDrawerVisible.value = false

  try {
    const res = await analysisApi.getTaskResult(task.task_id)
    const baseData =
      (res as any)?.data ||
      (res as any)?.data?.data

    reportData.value = {
      ...baseData,
      stock_name: (baseData as any)?.stock_name || fallbackName,
      stock_code: (baseData as any)?.stock_code || fallbackCode,
      analysis_type: (baseData as any)?.analysis_type || task.analysis_type || 'multi_agent'
    }
    reportTitle.value = `${reportData.value.stock_name || reportData.value.stock_code} - ${task.analysis_type === 'technical' ? '技术分析' : '多智能体分析'}`
    reportVisible.value = true
  } catch (e: any) {
    console.error('load task result failed:', e)
    const message = e?.message || '加载历史报告失败'
    if (message.includes('不存在') || message.includes('not found') || message.includes('404')) {
      tasks.value = tasks.value.filter(t => t.task_id !== task.task_id)
      if (runningTask.value?.task_id === task.task_id) runningTask.value = null
      reportVisible.value = false
      reportData.value = null
      reportTitle.value = ''
      currentReportTaskId.value = ''
      ElMessage.error('报告已不存在，已从列表移除')
      return
    }
    reportData.value = {
      ...(task.result_data || task),
      stock_name: fallbackName,
      stock_code: fallbackCode,
      analysis_type: task.analysis_type || 'multi_agent'
    }
    reportVisible.value = true
    ElMessage.error(message)
  } finally {
    reportLoading.value = false
  }
}

const viewCurrentResult = () => {
  if (!runningTask.value) return
  viewResult(runningTask.value)
}

const handleReportClose = () => {
  reportVisible.value = false
  reportData.value = null
  reportTitle.value = ''
  currentReportTaskId.value = ''
}

// ==================== 工具函数 ====================
const progressStatus = computed(() => {
  if (!runningTask.value) return '' as const
  if (runningTask.value.status === 'failed') return 'exception' as const
  return '' as const
})

const formatTime = (seconds: number): string => {
  if (!seconds || seconds <= 0) return '--'
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  if (m > 0) return `${m}分${s}秒`
  return `${s}秒`
}

const statusTag = (status: string): 'success' | 'primary' | 'info' | 'danger' | 'warning' => {
  const map: Record<string, 'success' | 'primary' | 'info' | 'danger' | 'warning'> = {
    completed: 'success',
    running: 'primary',
    processing: 'primary',
    queued: 'info',
    pending: 'info',
    failed: 'danger',
    cancelled: 'warning'
  }
  return map[status] || 'info'
}

const statusLabel = (status: string) => {
  const map: Record<string, string> = {
    completed: '已完成',
    running: '运行中',
    processing: '运行中',
    queued: '排队中',
    pending: '排队中',
    failed: '失败',
    cancelled: '已取消'
  }
  return map[status] || status
}

watch(searchKind, () => {
  selectedStock.value = null
  profileData.value = null
  runningTask.value = null
  resetSearchFlow()
})

// ==================== 生命周期 ====================
onMounted(async () => {
  loadReportFloatTop()
  window.addEventListener('resize', onWindowResize)

  await loadModels()
  await initDefaultModels()

  const code = route.query.code as string
  if (code) {
    searchKind.value = 'exact'
    searchText.value = code
    handleSearch()
  }
  await loadTasks()

  // 页面刷新后恢复进度轮询
  const activeTask = tasks.value.find(t => isActiveStatus(t.status))
  if (activeTask) {
    runningTask.value = activeTask
    showSteps.value = true
    startPolling(activeTask.task_id)
    await nextTick()
    progressCardRef.value?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', onWindowResize)
  window.removeEventListener('pointermove', onReportFloatPointerMove)
  window.removeEventListener('pointerup', onReportFloatPointerUp)
  window.removeEventListener('pointercancel', onReportFloatPointerUp)
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
  if (researchPreferencesSaveTimer) {
    clearTimeout(researchPreferencesSaveTimer)
    researchPreferencesSaveTimer = null
  }
  if (researchPreferencesSavedHintTimer) {
    clearTimeout(researchPreferencesSavedHintTimer)
    researchPreferencesSavedHintTimer = null
  }
})
</script>

<style scoped>
/* 搜索 */
.search-command-shell {
  --search-shell-border: rgba(73, 103, 160, 0.18);
  --search-shell-bg:
    linear-gradient(180deg, rgba(248, 251, 255, 0.98), rgba(239, 245, 255, 0.96)),
    radial-gradient(circle at top left, rgba(56, 139, 255, 0.1), transparent 34%);
  --search-shell-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 16px 34px rgba(42, 79, 140, 0.12);
  --search-glow-bg: radial-gradient(circle, rgba(46, 128, 255, 0.14), transparent 70%);
  --search-toggle-border: rgba(101, 132, 186, 0.22);
  --search-toggle-bg:
    linear-gradient(180deg, rgba(236, 244, 255, 0.98), rgba(222, 234, 252, 0.96)),
    radial-gradient(circle at top, rgba(91, 176, 255, 0.12), transparent 56%);
  --search-toggle-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 8px 22px rgba(44, 78, 132, 0.12);
  --search-toggle-hover-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    0 12px 26px rgba(44, 78, 132, 0.16);
  --search-toggle-ai-bg:
    linear-gradient(180deg, rgba(227, 249, 240, 0.98), rgba(210, 240, 229, 0.96)),
    radial-gradient(circle at top, rgba(34, 197, 94, 0.12), transparent 56%);
  --search-toggle-ai-border: rgba(56, 178, 104, 0.26);
  --search-toggle-icon-bg: rgba(58, 131, 233, 0.14);
  --search-toggle-icon-color: #2f7de4;
  --search-input-bg: rgba(255, 255, 255, 0.92);
  --search-input-border: rgba(125, 143, 177, 0.26);
  --search-input-border-hover: rgba(89, 129, 199, 0.34);
  --search-input-border-focus: rgba(84, 152, 255, 0.56);
  --search-input-focus-ring: rgba(46, 128, 255, 0.12);
  --search-input-text: var(--el-text-color-primary);
  --search-input-placeholder: rgba(79, 96, 128, 0.72);
  position: relative;
  overflow: hidden;
  padding: 10px;
  border-radius: 20px;
  border: 1px solid var(--search-shell-border);
  background: var(--search-shell-bg);
  box-shadow: var(--search-shell-shadow);
}
.search-command-shell__glow {
  position: absolute;
  inset: -30% auto auto -10%;
  width: 240px;
  height: 240px;
  border-radius: 999px;
  background: var(--search-glow-bg);
  pointer-events: none;
}
.search-row {
  position: relative;
  display: flex;
  gap: 10px;
  align-items: center;
}
.search-mode-toggle {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  height: 50px;
  min-width: 124px;
  padding: 0 14px;
  border-radius: 16px;
  border: 1px solid var(--search-toggle-border);
  background: var(--search-toggle-bg);
  color: var(--el-text-color-primary);
  cursor: pointer;
  transition:
    transform 0.22s ease,
    border-color 0.22s ease,
    box-shadow 0.22s ease,
    background 0.22s ease;
  box-shadow: var(--search-toggle-shadow);
}
.search-mode-toggle:hover {
  transform: translateY(-1px);
  border-color: rgba(92, 153, 255, 0.42);
  box-shadow: var(--search-toggle-hover-shadow);
}
.search-mode-toggle:active {
  transform: translateY(0);
}
.search-mode-toggle.is-ai .search-mode-toggle__icon {
  transform: rotate(180deg);
}
.search-mode-toggle.is-ai {
  background: var(--search-toggle-ai-bg);
  border-color: var(--search-toggle-ai-border);
}
.search-mode-toggle__icon-wrap {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 999px;
  background: var(--search-toggle-icon-bg);
  color: var(--search-toggle-icon-color);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.4);
}
.search-mode-toggle__icon {
  font-size: 14px;
  transition: transform 0.28s ease;
}
.search-mode-toggle__meta {
  display: flex;
  align-items: center;
  line-height: 1;
}
.search-mode-toggle__text {
  min-width: 0;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.01em;
  white-space: nowrap;
}
.search-input-frame {
  position: relative;
  flex: 1;
}
.search-mode-fade-enter-active,
.search-mode-fade-leave-active {
  transition:
    opacity 0.18s ease,
    transform 0.18s ease;
}
.search-mode-fade-enter-from,
.search-mode-fade-leave-to {
  opacity: 0;
  transform: translateY(4px);
}
.search-input {
  flex: 1;
}
.search-input :deep(.el-input__wrapper) {
  height: 50px;
  border-radius: 16px;
  background: var(--search-input-bg);
  box-shadow: inset 0 0 0 1px var(--search-input-border);
}
.search-input :deep(.el-input__wrapper:hover) {
  box-shadow: inset 0 0 0 1px var(--search-input-border-hover);
}
.search-input :deep(.el-input__wrapper.is-focus) {
  box-shadow:
    inset 0 0 0 1px var(--search-input-border-focus),
    0 0 0 4px var(--search-input-focus-ring);
}
.search-input :deep(.el-input__inner) {
  font-size: 14px;
  color: var(--search-input-text);
}
.search-input :deep(.el-input__inner::placeholder) {
  color: var(--search-input-placeholder);
}
.search-btn {
  min-width: 116px;
  height: 50px;
  padding: 0 18px;
  border-radius: 16px;
  border: 0;
  background: linear-gradient(135deg, #2459a6, #3e74b8);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.08),
    0 14px 30px rgba(25, 71, 140, 0.28);
}
html.dark .search-command-shell {
  --search-shell-border: rgba(110, 141, 196, 0.18);
  --search-shell-bg:
    linear-gradient(180deg, rgba(8, 15, 28, 0.96), rgba(5, 10, 20, 0.98)),
    radial-gradient(circle at top left, rgba(56, 139, 255, 0.08), transparent 34%);
  --search-shell-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.04),
    0 20px 46px rgba(3, 8, 18, 0.28);
  --search-glow-bg: radial-gradient(circle, rgba(46, 128, 255, 0.12), transparent 70%);
  --search-toggle-border: rgba(106, 145, 214, 0.22);
  --search-toggle-bg:
    linear-gradient(180deg, rgba(16, 34, 66, 0.95), rgba(10, 20, 40, 0.95)),
    radial-gradient(circle at top, rgba(91, 176, 255, 0.12), transparent 56%);
  --search-toggle-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.05),
    0 10px 24px rgba(5, 10, 20, 0.16);
  --search-toggle-hover-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.06),
    0 16px 28px rgba(5, 10, 20, 0.26);
  --search-toggle-ai-bg:
    linear-gradient(180deg, rgba(10, 39, 49, 0.96), rgba(7, 28, 36, 0.96)),
    radial-gradient(circle at top, rgba(34, 197, 94, 0.12), transparent 56%);
  --search-toggle-ai-border: rgba(56, 178, 104, 0.26);
  --search-toggle-icon-bg: rgba(82, 168, 255, 0.14);
  --search-toggle-icon-color: #8cc9ff;
  --search-input-bg: rgba(6, 12, 24, 0.82);
  --search-input-border: rgba(103, 117, 145, 0.28);
  --search-input-border-hover: rgba(113, 149, 209, 0.38);
  --search-input-border-focus: rgba(84, 152, 255, 0.56);
  --search-input-focus-ring: rgba(46, 128, 255, 0.1);
  --search-input-text: var(--el-text-color-primary);
  --search-input-placeholder: rgba(201, 210, 228, 0.66);
}
.search-btn:hover {
  background: linear-gradient(135deg, #2a64b7, #4882ca);
  transform: translateY(-1px);
}
.search-btn:active {
  transform: translateY(0);
}
@media (prefers-reduced-motion: reduce) {
  .search-mode-toggle,
  .search-mode-toggle__icon,
  .search-btn,
  .search-mode-fade-enter-active,
  .search-mode-fade-leave-active {
    transition: none;
  }
}
@media (max-width: 900px) {
  .search-command-shell {
    padding: 10px;
  }
  .search-row {
    flex-wrap: wrap;
  }
  .search-mode-toggle {
    min-width: 118px;
  }
  .search-input-frame {
    min-width: 0;
    width: calc(100% - 144px);
  }
  .search-btn {
    width: 100%;
  }
}
@media (max-width: 640px) {
  .search-row {
    gap: 10px;
  }
  .search-mode-toggle,
  .search-input :deep(.el-input__wrapper),
  .search-btn {
    height: 48px;
  }
  .search-mode-toggle {
    width: 100%;
    min-width: 0;
  }
  .search-input-frame {
    width: 100%;
  }
}

/* 智能搜索结果 */
.candidate-header,
.industry-stock-header,
.analysis-toolbar,
.industry-stock-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.candidate-header {
  gap: 8px;
}
.candidate-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.candidate-item {
  padding: 14px 16px;
  border: 1px solid var(--el-border-color-light);
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s ease;
}
.candidate-item:hover {
  border-color: var(--el-color-primary);
  box-shadow: 0 8px 20px rgba(64, 158, 255, 0.08);
}
.candidate-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.candidate-title {
  font-size: 16px;
  font-weight: 600;
}
.candidate-reason {
  margin: 8px 0 10px;
  line-height: 1.6;
  color: var(--el-text-color-regular);
}
.candidate-meta,
.industry-stock-header-left,
.industry-stock-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.industry-stock-name-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.industry-stock-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
.analysis-toolbar {
  margin-bottom: 12px;
}
.analysis-sync-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
  padding: 14px 16px;
  border: 1px solid var(--el-border-color-light);
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(248, 113, 113, 0.08), rgba(255, 255, 255, 0.92));
}
.analysis-sync-toolbar__meta {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.analysis-sync-toolbar__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}
.analysis-sync-toolbar__hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.5;
}
.analysis-toolbar-hint,
.stock-total-text {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.industry-stock-actions {
  gap: 8px;
  justify-content: flex-start;
}
.stock-name {
  font-weight: 600;
  font-size: 14px;
}
.stock-code {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.price-up {
  color: var(--el-color-danger);
}
.price-down {
  color: var(--el-color-success);
}

/* 配置卡片 */
.config-card {
  margin-top: 12px;
  --multi-agent-accent: var(--el-color-primary);
  --multi-agent-accent-soft: color-mix(in srgb, var(--el-color-primary) 14%, transparent);
  --multi-agent-accent-border: color-mix(
    in srgb,
    var(--el-color-primary) 22%,
    var(--el-border-color-lighter)
  );
  --multi-agent-panel-bg: var(--el-fill-color-blank);
  --multi-agent-panel-bg-secondary: var(--el-fill-color-light);
  --multi-agent-panel-border: var(--el-border-color-lighter);
  --multi-agent-card-shadow: 0 10px 24px
    color-mix(in srgb, var(--el-text-color-primary) 8%, transparent);
  --multi-agent-button-start: color-mix(in srgb, var(--el-color-primary) 88%, #0f172a);
  --multi-agent-button-end: color-mix(
    in srgb,
    var(--el-color-success) 78%,
    var(--el-color-primary)
  );
  --multi-agent-button-shadow: 0 14px 28px
    color-mix(in srgb, var(--el-color-primary) 26%, transparent);
}
.config-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
}
.config-card-header--interactive {
  cursor: pointer;
}
.config-card-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
}
.config-card-header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
}
.header-model-picker {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 10px;
  border-radius: 12px;
  background: linear-gradient(
    135deg,
    color-mix(in srgb, var(--el-color-primary) 10%, var(--el-fill-color-light)),
    color-mix(in srgb, var(--el-color-success) 8%, var(--el-fill-color-light))
  );
  border: 1px solid var(--multi-agent-accent-border);
}
.header-model-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}
.header-expand-button {
  width: 34px;
  height: 34px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--el-border-color-light);
  border-radius: 10px;
  background: var(--multi-agent-panel-bg);
  color: var(--el-text-color-secondary);
  cursor: pointer;
  transition:
    transform 0.2s ease,
    border-color 0.2s ease,
    color 0.2s ease,
    background 0.2s ease;
}
.header-expand-button:hover {
  color: var(--el-color-primary);
  border-color: var(--el-color-primary-light-5);
  background: var(--el-color-primary-light-9);
}
.header-expand-button:focus-visible {
  outline: 2px solid var(--el-color-primary-light-5);
  outline-offset: 2px;
}
.expand-icon {
  transition: transform 0.2s;
}
.expand-icon.rotated {
  transform: rotate(180deg);
}

/* 表单 */
.form-row {
  display: flex;
  gap: 16px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.form-item {
  flex: 1;
  min-width: 180px;
}
.form-label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
  margin-bottom: 4px;
}
.form-section-inner {
  margin-bottom: 12px;
}
.block-heading {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
}
.help-icon {
  font-size: 14px;
  color: var(--el-text-color-placeholder);
  cursor: help;
  vertical-align: middle;
}
.multi-agent-panel {
  padding-top: 4px;
}
.multi-agent-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(280px, 0.8fr);
  gap: 14px;
  align-items: stretch;
}
.multi-agent-block {
  padding: 14px;
  border-radius: 16px;
  border: 1px solid var(--multi-agent-panel-border);
  background:
    radial-gradient(circle at top right, var(--multi-agent-accent-soft), transparent 38%),
    linear-gradient(180deg, var(--multi-agent-panel-bg), var(--multi-agent-panel-bg-secondary));
}
.multi-agent-block--action {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

/* 分析深度 */
.depth-selector {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.depth-option {
  flex: 1;
  min-width: 130px;
  padding: 10px;
  border-radius: 8px;
  border: 2px solid var(--el-border-color);
  cursor: pointer;
  text-align: center;
  transition: all 0.2s;
}
.depth-option:hover {
  border-color: var(--el-color-primary-light-5);
}
.depth-option.active {
  border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  transform: translateY(-2px);
  box-shadow: 0 4px 8px rgba(0, 0, 0, 0.08);
}
.depth-icon {
  font-size: 20px;
  margin-bottom: 4px;
}
.depth-name {
  font-weight: 600;
  font-size: 13px;
}
.depth-desc {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}
.depth-time {
  font-size: 10px;
  color: var(--el-text-color-placeholder);
  margin-top: 2px;
}

/* 分析师 */
.analyst-auto-grid {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.analyst-auto-grid--compact {
  gap: 7px;
}
.analyst-auto-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--el-fill-color-light);
  border: 1px solid var(--el-border-color-lighter);
}
.analyst-auto-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--el-text-color-regular);
}
.field-hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin: 10px 0 0;
  line-height: 1.6;
}
.execution-brief {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 14px;
}
.execution-brief-item {
  padding: 12px 14px;
  border-radius: 12px;
  background: color-mix(in srgb, var(--multi-agent-panel-bg) 88%, transparent);
  border: 1px solid var(--multi-agent-panel-border);
  box-shadow: var(--multi-agent-card-shadow);
}
.execution-brief-item strong {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  line-height: 1.45;
}
.execution-brief-label {
  display: block;
  margin-bottom: 4px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--multi-agent-accent);
}
.launch-button {
  width: 100%;
  min-height: 48px;
  border: none;
  border-radius: 14px;
  background: linear-gradient(
    135deg,
    var(--multi-agent-button-start),
    var(--multi-agent-button-end)
  );
  box-shadow: var(--multi-agent-button-shadow);
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease,
    filter 0.2s ease;
}
.launch-button:hover {
  transform: translateY(-1px);
  box-shadow: 0 18px 32px color-mix(in srgb, var(--el-color-primary) 32%, transparent);
  filter: saturate(1.05);
}
.launch-button:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--el-color-primary) 30%, transparent);
  outline-offset: 2px;
}
.launch-button.is-disabled,
.launch-button.is-loading {
  box-shadow: none;
}

html.dark .config-card {
  --multi-agent-accent-soft: color-mix(in srgb, var(--el-color-primary) 18%, transparent);
  --multi-agent-accent-border: color-mix(
    in srgb,
    var(--el-color-primary) 30%,
    var(--el-border-color)
  );
  --multi-agent-panel-bg: color-mix(in srgb, var(--el-bg-color) 92%, transparent);
  --multi-agent-panel-bg-secondary: color-mix(
    in srgb,
    var(--el-fill-color-light) 78%,
    var(--el-bg-color)
  );
  --multi-agent-panel-border: color-mix(in srgb, var(--el-border-color) 92%, transparent);
  --multi-agent-card-shadow: 0 10px 24px rgba(0, 0, 0, 0.22);
  --multi-agent-button-start: color-mix(in srgb, var(--el-color-primary) 76%, #111827);
  --multi-agent-button-end: color-mix(in srgb, var(--el-color-success) 68%, #0f172a);
  --multi-agent-button-shadow: 0 14px 28px rgba(0, 0, 0, 0.26);
}

/* 分析理论标签 */
.analyzer-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}
.analyzer-tag {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 6px 12px;
  border-radius: 20px;
  border: 1px solid var(--el-border-color);
  cursor: pointer;
  transition: all 0.2s;
  font-size: 13px;
}
.analyzer-tag:hover {
  border-color: var(--el-color-primary-light-5);
}
.analyzer-tag--selected {
  border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
}
.tag-icon {
  font-size: 14px;
}
.analyzer-actions {
  margin-top: 8px;
  display: flex;
  gap: 8px;
}

/* 信号强度 */
.slider-wrap {
  padding: 0 8px;
}
.hint-text {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 8px;
}

/* 高级配置 */
.advanced-section {
  margin-top: 12px;
  padding: 12px;
  border-radius: 8px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-light);
}
.advanced-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 8px;
}
.mini-label {
  font-size: 11px;
  color: var(--el-text-color-secondary);
  margin-bottom: 2px;
  display: block;
}

/* 操作按钮 */
.config-action {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--el-border-color-light);
}
.mode-desc {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin-bottom: 12px;
}

@media (max-width: 900px) {
  .config-card-header {
    align-items: flex-start;
  }
  .config-card-header-actions {
    width: 100%;
    justify-content: space-between;
    flex-wrap: wrap;
  }
  .header-model-picker {
    flex: 1;
    min-width: 0;
  }
  .multi-agent-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .config-card-header {
    flex-direction: column;
    align-items: stretch;
  }
  .config-card-header-actions {
    margin-left: 0;
  }
  .header-model-picker {
    width: 100%;
  }
}

/* 进度 */
.progress-section {
  margin-top: 12px;
}
.progress-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  font-size: 14px;
  font-weight: 600;
}
.progress-actions {
  display: flex;
  gap: 8px;
}
.progress-message {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}

/* 当前步骤 */
.current-step-text {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  padding: 6px 10px;
  background: var(--el-color-primary-light-9);
  border-radius: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--el-color-primary);
}

.time-estimate {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 6px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  .time-total {
    color: var(--el-text-color-placeholder);
  }
}

/* 步骤时间线 */
.steps-timeline {
  margin-top: 10px;
}
.steps-toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  font-size: 12px;
  color: var(--el-text-color-secondary);
  padding: 4px 0;
}
.steps-toggle .el-icon {
  transition: transform 0.2s;
}
.steps-toggle .el-icon.rotated {
  transform: rotate(180deg);
}

.steps-list {
  padding: 4px 0 2px 4px;
}
.step-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 3px 0;
}
.step-icon {
  width: 18px;
  display: flex;
  justify-content: center;
  padding-top: 1px;
}
.step-done {
  color: var(--el-color-success);
}
.step-running {
  color: var(--el-color-primary);
}
.step-failed {
  color: var(--el-color-danger);
}
.step-pending {
  color: var(--el-text-color-placeholder);
}
.step-body {
  flex: 1;
}
.step-name {
  font-size: 12px;
  color: var(--el-text-color-regular);
}
.step-completed .step-name {
  color: var(--el-text-color-secondary);
}
.completed-icon {
  color: var(--el-color-success);
  font-size: 18px;
}
@keyframes rotating {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}
.rotating-icon {
  animation: rotating 1.5s linear infinite;
}

/* 任务面板 */
.task-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.task-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--el-fill-color-lighter);
  gap: 12px;
  flex-wrap: wrap;
}
.task-info {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.task-stock {
  font-weight: 600;
  font-size: 14px;
}
.task-type {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.task-progress {
  flex: 1;
  min-width: 120px;
  max-width: 200px;
}
.task-actions {
  display: flex;
  gap: 4px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

/* 投研报告浮动按钮 */
.report-float-btn {
  position: fixed;
  right: 16px;
  z-index: 500;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--el-color-primary), var(--el-color-primary-dark-2));
  color: #fff;
  box-shadow: 0 4px 20px rgba(64, 158, 255, 0.45);
  cursor: grab;
  transition:
    transform 0.25s,
    box-shadow 0.25s,
    background 0.25s;
  font-weight: 600;
  user-select: none;
  touch-action: none;
}
.report-float-btn:hover {
  transform: scale(1.08);
  box-shadow: 0 6px 28px rgba(64, 158, 255, 0.6);
}
.report-float-btn:active {
  cursor: grabbing;
}
.report-float-btn.has-active {
  animation: pulse-glow 2s ease-in-out infinite;
}
.float-btn-label {
  font-size: 10px;
  line-height: 1;
  letter-spacing: 1px;
  opacity: 0.95;
}

@keyframes pulse-glow {
  0%,
  100% {
    box-shadow: 0 4px 20px rgba(64, 158, 255, 0.45);
  }
  50% {
    box-shadow: 0 6px 32px rgba(64, 158, 255, 0.75);
  }
}

/* 抽屉任务列表 */
.task-list-drawer {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.task-item-drawer {
  padding: 14px;
  border-radius: 10px;
  cursor: pointer;
  transition: border-color 0.2s;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-light);
}
.task-item-drawer:hover {
  border-color: var(--el-color-primary-light-3);
}
.task-item-drawer.tracked-task {
  border-color: var(--el-color-primary);
  border-width: 2px;
  padding: 13px;
}
.drawer-task-count {
  font-size: 12px;
  font-weight: normal;
  color: var(--el-text-color-secondary);
  margin-left: 8px;
}
.task-item-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}
.task-item-header {
  display: flex;
  align-items: center;
  gap: 8px;
}
.task-stock-name {
  font-weight: 600;
  font-size: 15px;
}
.task-stock-code {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
  font-family: monospace;
}
.task-item-meta {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-bottom: 8px;
}
.task-item-progress {
  margin-bottom: 8px;
}
.task-message {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}
.task-step-text {
  font-size: 12px;
  color: var(--el-color-primary);
  margin-top: 6px;
  display: flex;
  align-items: center;
  gap: 4px;
}
.task-item-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}
</style>
