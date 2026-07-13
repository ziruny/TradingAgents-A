<template>
  <div class="dashboard ta-page">
    <!-- 欢迎区域 -->
    <div class="welcome-section ta-page-header">
      <div class="welcome-content ta-page-header__left">
        <h1 class="welcome-title ta-page-title">
          欢迎使用 智投罗盘
        </h1>
        <p class="welcome-subtitle ta-page-subtitle">
          现代化的多智能体交易分析平台，辅助你掌握更全面的市场视角分析股票
        </p>
      </div>
      <div class="welcome-actions ta-page-header__right">
        <el-button type="primary" size="large" @click="quickAnalysis">
          <el-icon><TrendCharts /></el-icon>
          快速分析
        </el-button>
        <el-button size="large" @click="goToResearch">
          <el-icon><TrendCharts /></el-icon>
          智能投研
        </el-button>
        <el-button size="large" @click="goToHotSpot">
          <el-icon><ChatLineRound /></el-icon>
          热点捕捉
        </el-button>
      </div>
    </div>

    <!-- 数据概览区域 -->
    <div class="data-overview-section">
      <div class="overview-card">
        <div class="card-icon">
          <el-icon><TrendCharts /></el-icon>
        </div>
        <div class="card-content">
          <div class="card-label">总分析次数</div>
          <div class="card-value">
            <CountUp :endValue="userStats.totalAnalyses" :duration="2000" />
          </div>
        </div>
      </div>

      <div class="overview-card">
        <div class="card-icon warning">
          <el-icon><Clock /></el-icon>
        </div>
        <div class="card-content">
          <div class="card-label">剩余配额</div>
          <div class="card-value">
            <CountUp :endValue="userStats.quotaRemaining" :duration="2000" :useGrouping="false" />
            <span class="card-total">/ {{ userStats.dailyQuota }}</span>
          </div>
        </div>
      </div>
    </div>



    <!-- 主要功能区域 -->
    <div class="main-content-grid ta-section">
      <!-- 最近分析 -->
      <el-card class="recent-analyses-card ta-card" header="最近分析">
        <!-- 桌面端：表格 -->
        <el-table :data="recentAnalyses" style="width: 100%" class="desktop-table">
          <el-table-column prop="stock_code" label="股票代码" width="120" />
          <el-table-column prop="stock_name" label="股票名称" width="150" />
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="getStatusType(row.status)">
                {{ getStatusText(row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="180">
            <template #default="{ row }">
              {{ formatTime(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作">
            <template #default="{ row }">
              <el-button type="text" size="small" @click="viewAnalysis(row)">
                查看
              </el-button>
              <el-button
                v-if="row.status === 'completed'"
                type="text"
                size="small"
                @click="downloadReport(row)"
              >
                下载
              </el-button>
            </template>
          </el-table-column>
        </el-table>

        <!-- 移动端：时间线 -->
        <div class="mobile-timeline">
          <div
            v-for="(task, index) in recentAnalyses"
            :key="task.task_id"
            class="timeline-item"
            @click="viewAnalysis(task)"
          >
            <div class="timeline-dot" :class="getStatusClass(task.status)"></div>
            <div v-if="index < recentAnalyses.length - 1" class="timeline-line"></div>
            <div class="timeline-content">
              <div class="task-header">
                <div class="task-info">
                  <span class="stock-code">{{ task.stock_code || task.symbol }}</span>
                  <span class="stock-name">{{ task.stock_name }}</span>
                </div>
                <el-tag :type="getStatusType(task.status)" size="small">
                  {{ getStatusText(task.status) }}
                </el-tag>
              </div>
              <div class="task-time">
                <el-icon><Clock /></el-icon>
                <span>{{ formatTime(task.created_at) }}</span>
              </div>
              <div class="task-actions">
                <el-button type="primary" size="small" text @click.stop="viewAnalysis(task)">
                  查看详情
                </el-button>
                <el-button
                  v-if="task.status === 'completed'"
                  type="success"
                  size="small"
                  text
                  @click.stop="downloadReport(task)"
                >
                  下载报告
                </el-button>
              </div>
            </div>
          </div>
        </div>

        <div class="table-footer">
          <el-button type="text" @click="goToHistory">
            查看全部历史 <el-icon><ArrowRight /></el-icon>
          </el-button>
        </div>
      </el-card>

      <!-- 市场快讯 -->
      <el-card class="market-news-card ta-card">
        <template #header>
          <span>市场快讯</span>
        </template>
        <div v-if="marketNews.length > 0" class="news-list">
          <div
            v-for="news in marketNews"
            :key="news.id"
            class="news-item"
            @click="openNewsUrl(news.url)"
          >
            <div class="news-title">{{ news.title }}</div>
            <div class="news-time">{{ formatTime(news.time) }}</div>
          </div>
        </div>
        <div v-else class="empty-state">
          <el-icon class="empty-icon"><InfoFilled /></el-icon>
          <p>暂无市场快讯</p>
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import {
  TrendCharts,
  Search,
  ArrowRight,
  InfoFilled,
  Clock,
  ChatLineRound
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import type { AnalysisTask, AnalysisStatus } from '@/types/analysis'
import CountUp from '@/components/base/CountUp.vue'
import { analysisApi } from '@/api/analysis'
import { newsApi } from '@/api/news'
import { subscriptionApi } from '@/api/subscription'

const router = useRouter()
const authStore = useAuthStore()

// 响应式数据
const userStats = ref({
  totalAnalyses: 0,
  successfulAnalyses: 0,
  dailyQuota: 0,
  quotaRemaining: 0,
  dailyUsed: 0,
  concurrentLimit: 3
})

const systemStatus = ref({
  api: true,
  queue: true,
  database: true
})

void systemStatus

const queueStats = ref({
  pending: 0,
  processing: 0,
  completed: 0,
  failed: 0
})

void queueStats

const recentAnalyses = ref<AnalysisTask[]>([])

// 市场快讯数据
const marketNews = ref<any[]>([])



// 方法
const quickAnalysis = () => {
  router.push('/research-assistant')
}

const goToResearch = () => {
  router.push('/research-assistant')
}

const goToHotSpot = () => {
  router.push('/hot-spot')
}

const goToHistory = () => {
  router.push('/research-assistant')
}

const viewAnalysis = (analysis: AnalysisTask) => {
  router.push('/research-assistant')
}

const downloadReport = async (analysis: AnalysisTask) => {
  try {
    const taskId = analysis.task_id
    const res = await fetch(`/api/analysis/tasks/${taskId}/download?format=markdown`, {
      headers: {
        'Authorization': `Bearer ${authStore.token}`
      }
    })
    if (!res.ok) {
      console.error(`下载失败：HTTP ${res.status}`)
      ElMessage.error('下载失败，报告可能尚未生成')
      return
    }
    const blob = await res.blob()
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    const code = (analysis as any).stock_code || (analysis as any).stock_symbol || 'stock'
    const dateStr = (analysis as any).analysis_date || (analysis as any).start_time || ''
    a.download = `${code}_分析报告_${String(dateStr).slice(0,10)}.md`
    document.body.appendChild(a)
    a.click()
    window.URL.revokeObjectURL(url)
    document.body.removeChild(a)
    ElMessage.success('报告已开始下载')
  } catch (err) {
    console.error('下载报告出错:', err)
    ElMessage.error('下载失败，请稍后重试')
  }
}

const openNewsUrl = (url?: string) => {
  if (url) {
    window.open(url, '_blank')
  } else {
    ElMessage.info('该新闻暂无详情链接')
  }
}

const getStatusType = (status: string | AnalysisStatus): 'success' | 'info' | 'warning' | 'danger' => {
  const statusMap: Record<string, 'success' | 'info' | 'warning' | 'danger'> = {
    pending: 'info',
    processing: 'warning',
    running: 'warning',
    completed: 'success',
    failed: 'danger',
    cancelled: 'info'
  }
  return statusMap[status] || 'info'
}

const getStatusText = (status: string | AnalysisStatus) => {
  const statusMap: Record<string, string> = {
    pending: '等待中',
    processing: '处理中',
    running: '处理中',
    completed: '已完成',
    failed: '失败',
    cancelled: '已取消'
  }
  return statusMap[status] || String(status)
}

const getStatusClass = (status: string | AnalysisStatus) => {
  const statusMap: Record<string, string> = {
    pending: 'status-pending',
    processing: 'status-processing',
    running: 'status-processing',
    completed: 'status-completed',
    failed: 'status-failed',
    cancelled: 'status-cancelled'
  }
  return statusMap[status] || 'status-pending'
}

import { formatDateTime } from '@/utils/datetime'

const formatTime = (time: string) => {
  return formatDateTime(time)
}

const loadRecentAnalyses = async () => {
  try {
    // 使用任务中心的用户任务接口，获取最近10条
    const res = await analysisApi.getTaskList({
      limit: 10,
      offset: 0,
      // 不限定状态，展示最近任务；如需仅展示已完成可设为 'completed'
      status: undefined
    })

    // 兼容不同返回结构（ApiResponse 或直接 data）
    const body: any = (res as any)?.data?.data || (res as any)?.data || res || {}
    const tasks = body.tasks || []

    recentAnalyses.value = tasks
    userStats.value.totalAnalyses = body.total ?? tasks.length
    userStats.value.successfulAnalyses = tasks.filter((item: any) => item.status === 'completed').length
  } catch (error) {
    console.error('加载最近分析失败:', error)
    recentAnalyses.value = []
  }
}

const loadMarketNews = async () => {
  try {
    // 先尝试获取最近 24 小时的新闻
    let response = await newsApi.getLatestNews(undefined, 10, 24)

    // 如果最近 24 小时没有新闻，则获取最新的 10 条（不限时间）
    if (response.success && response.data && response.data.news.length === 0) {
      response = await newsApi.getLatestNews(undefined, 10, 24 * 365) // 回溯 1 年
    }

    if (response.success && response.data) {
      marketNews.value = response.data.news.map((item: any) => ({
        id: item.id || item.title,
        title: item.title,
        time: item.publish_time,
        url: item.url,
        source: item.source
      }))
    }
  } catch (error) {
    console.error('加载市场快讯失败:', error)
    // 如果加载失败，显示提示信息
    marketNews.value = []
  }
}

// 加载用户统计数据
const loadUserStats = async () => {
  try {
    // 获取订阅信息（包含配额）
    const subResponse = await subscriptionApi.getMySubscription()
    
    console.log('📊 订阅数据响应:', subResponse)
    
    if (subResponse.success && subResponse.data) {
      const subscription = subResponse.data.subscription
      console.log('📊 订阅信息:', subscription)
      
      if (subscription) {
        const quotaTotal = subscription.quota_total || 1000
        const quotaRemaining = subscription.quota_remaining || 0
        
        console.log('📊 原始配额数据:', {
          quota_total: subscription.quota_total,
          quota_remaining: subscription.quota_remaining,
          quotaTotal,
          quotaRemaining
        })
        
        userStats.value.dailyQuota = quotaTotal
        // 修复：确保 quota_remaining 不大于 quota_total
        userStats.value.quotaRemaining = Math.min(quotaRemaining, quotaTotal)
        userStats.value.dailyUsed = quotaTotal - userStats.value.quotaRemaining
        
        console.log('📊 修正后的配额数据:', {
          dailyQuota: userStats.value.dailyQuota,
          quotaRemaining: userStats.value.quotaRemaining,
          dailyUsed: userStats.value.dailyUsed
        })
      }
    }
  } catch (error) {
    console.error('加载用户统计数据失败:', error)
  }
}

// 生命周期
onMounted(async () => {
  // 加载用户统计数据
  await loadUserStats()
  // 加载最近分析
  await loadRecentAnalyses()
  // 加载市场快讯
  await loadMarketNews()
})
</script>

<style lang="scss" scoped>
// 导入设计系统
@import '@/styles/variables/colors';
@import '@/styles/variables/shadows';
@import '@/styles/variables/animations';
@import '@/styles/variables/claymorphism';
@import '@/styles/mixins/claymorphism';
@import '@/styles/mixins/responsive';

.dashboard {
  --ta-dashboard-gap: 12px;
  
  // 移动端适配
  @include mobile {
    --ta-dashboard-gap: 12px;
    padding: 12px;
  }

  .welcome-section {
    background: $gradient-primary;
    border-radius: var(--ta-card-radius);
    padding: 24px;
    color: white;
    margin-bottom: 0;

    .welcome-content {
      .welcome-title {
        font-size: 22px;
        font-weight: 800;
        margin: 0 0 8px 0;
        display: flex;
        align-items: center;
        gap: 16px;

        .version-badge {
          background: rgba(255, 255, 255, 0.2);
          padding: 4px 12px;
          border-radius: 20px;
          font-size: 14px;
          font-weight: 400;
        }
      }

      .welcome-subtitle {
        font-size: 13px;
        color: white;
        margin: 0;
      }
    }

    .welcome-actions {
      display: flex;
      gap: 16px;

      // 快速分析按钮 - 马卡龙蓝色渐变
      :deep(.el-button.el-button--primary) {
        @include clay-button($clay-radius-base);
        background: linear-gradient(135deg, #a8d8ff 0%, #7ec8ff 100%);
        border: 1px solid rgba(255, 255, 255, 0.5);
        color: #1a5490;
        font-weight: 600;
        
        &:hover {
          background: linear-gradient(135deg, #b8e2ff 0%, #8ed2ff 100%);
          border-color: rgba(255, 255, 255, 0.7);
        }
        
        &:active {
          background: linear-gradient(135deg, #98ceff 0%, #6ebeff 100%);
          border-color: rgba(255, 255, 255, 0.4);
        }
        
        // 暗色主题
        html.dark & {
          background: linear-gradient(135deg, #4a7ba7 0%, #3a6b97 100%);
          border-color: rgba(255, 255, 255, 0.2);
          color: #e3f2ff;
          
          &:hover {
            background: linear-gradient(135deg, #5a8bb7 0%, #4a7ba7 100%);
            border-color: rgba(255, 255, 255, 0.3);
          }
          
          &:active {
            background: linear-gradient(135deg, #3a6b97 0%, #2a5b87 100%);
            border-color: rgba(255, 255, 255, 0.15);
          }
        }
      }

      // 智能投研按钮 - 马卡龙粉色渐变
      :deep(.el-button:nth-child(2)) {
        @include clay-button($clay-radius-base);
        background: linear-gradient(135deg, #ffc4d6 0%, #ffaac8 100%);
        border: 1px solid rgba(255, 255, 255, 0.5);
        color: #a03060;
        font-weight: 500;
        
        &:hover {
          background: linear-gradient(135deg, #ffd4e6 0%, #ffbad8 100%);
          border-color: rgba(255, 255, 255, 0.7);
        }
        
        &:active {
          background: linear-gradient(135deg, #ffb4c6 0%, #ff9ab8 100%);
          border-color: rgba(255, 255, 255, 0.4);
        }
        
        // 暗色主题
        html.dark & {
          background: linear-gradient(135deg, #8a5070 0%, #7a4060 100%);
          border-color: rgba(255, 255, 255, 0.2);
          color: #ffe3f0;
          
          &:hover {
            background: linear-gradient(135deg, #9a6080 0%, #8a5070 100%);
            border-color: rgba(255, 255, 255, 0.3);
          }
          
          &:active {
            background: linear-gradient(135deg, #7a4060 0%, #6a3050 100%);
            border-color: rgba(255, 255, 255, 0.15);
          }
        }
      }

      // 热点捕捉按钮 - 马卡龙绿色渐变
      :deep(.el-button:nth-child(3)) {
        @include clay-button($clay-radius-base);
        background: linear-gradient(135deg, #b8e6d5 0%, #9eddc5 100%);
        border: 1px solid rgba(255, 255, 255, 0.5);
        color: #2d7a5f;
        font-weight: 500;
        
        &:hover {
          background: linear-gradient(135deg, #c8f6e5 0%, #aeddd5 100%);
          border-color: rgba(255, 255, 255, 0.7);
        }
        
        &:active {
          background: linear-gradient(135deg, #a8d6c5 0%, #8ecdb5 100%);
          border-color: rgba(255, 255, 255, 0.4);
        }
        
        // 暗色主题
        html.dark & {
          background: linear-gradient(135deg, #4a8a70 0%, #3a7a60 100%);
          border-color: rgba(255, 255, 255, 0.2);
          color: #d5f5e8;
          
          &:hover {
            background: linear-gradient(135deg, #5a9a80 0%, #4a8a70 100%);
            border-color: rgba(255, 255, 255, 0.3);
          }
          
          &:active {
            background: linear-gradient(135deg, #3a7a60 0%, #2a6a50 100%);
            border-color: rgba(255, 255, 255, 0.15);
          }
        }
      }
    }
  }

  // 数据概览区域
  .data-overview-section {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: var(--ta-dashboard-gap);
    margin: var(--ta-dashboard-gap) 0;

    .overview-card {
      background: linear-gradient(135deg, var(--el-fill-color-blank) 0%, var(--el-fill-color-light) 100%);
      border: 1px solid var(--el-border-color-lighter);
      border-radius: 12px;
      padding: 20px;
      display: flex;
      align-items: center;
      gap: 16px;
      transition: all $duration-base $ease-in-out;
      cursor: pointer;

      &:hover {
        transform: translateY(-4px);
        box-shadow: $shadow-lg;
        border-color: var(--el-color-primary);
      }

      .card-icon {
        width: 48px;
        height: 48px;
        border-radius: 12px;
        background: $gradient-primary;
        display: flex;
        align-items: center;
        justify-content: center;
        color: white;
        font-size: 24px;
        flex-shrink: 0;

        &.success {
          background: $gradient-success;
        }

        &.warning {
          background: $gradient-warning;
        }

        &.info {
          background: linear-gradient(135deg, var(--el-color-info-light-3) 0%, var(--el-color-info) 100%);
        }
      }

      .card-content {
        flex: 1;

        .card-label {
          font-size: 13px;
          color: var(--el-text-color-secondary);
          margin-bottom: 4px;
        }

        .card-value {
          font-size: 24px;
          font-weight: 700;
          color: var(--el-text-color-primary);
          display: flex;
          align-items: baseline;
          gap: 4px;

          .card-total {
            font-size: 14px;
            font-weight: 400;
            color: var(--el-text-color-secondary);
          }
        }
      }
    }
  }

  // 网格布局
  .main-content-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: var(--ta-dashboard-gap);
    margin-top: var(--ta-dashboard-gap);
  }

  .quick-actions-card {
    .quick-actions {
      display: grid;
      gap: 16px;

      .action-item {
        display: flex;
        align-items: center;
        gap: 16px;
        padding: 20px;
        border: 1px solid var(--el-border-color-lighter);
        border-radius: 12px;
        cursor: pointer;
        transition: all $duration-base $ease-in-out;

        &:hover {
          border-color: var(--el-color-primary);
          background-color: var(--el-color-primary-light-9);
        }

        .action-icon {
          width: 40px;
          height: 40px;
          border-radius: 8px;
          background: var(--el-color-primary-light-8);
          display: flex;
          align-items: center;
          justify-content: center;
          color: var(--el-color-primary);
          font-size: 20px;
        }

        .action-content {
          flex: 1;

          h3 {
            margin: 0 0 4px 0;
            font-size: 16px;
            font-weight: 600;
            color: var(--el-text-color-primary);
          }

          p {
            margin: 0;
            font-size: 14px;
            color: var(--el-text-color-regular);
          }
        }

        .action-arrow {
          color: var(--el-text-color-placeholder);
          transition: transform $duration-base $ease-in-out;
        }

        &:hover .action-arrow {
          transform: translateX(4px);
        }
      }
    }
  }

  .recent-analyses-card {
    // 桌面端显示表格，隐藏时间线
    .desktop-table {
      display: table;
    }
    
    .mobile-timeline {
      display: none;
    }
    
    .table-footer {
      text-align: center;
      margin-top: 16px;
    }
  }

  .system-status-card {
    .status-item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 8px 0;

      &:not(:last-child) {
        border-bottom: 1px solid var(--el-border-color-lighter);
      }

      .status-label {
        color: var(--el-text-color-regular);
      }

      .status-value {
        font-weight: 600;
        color: var(--el-text-color-primary);
      }
    }
  }

  .market-news-card {
    .news-list {
      .news-item {
        padding: 12px 0;
        cursor: pointer;
        border-bottom: 1px solid var(--el-border-color-lighter);

        &:last-child {
          border-bottom: none;
        }

        &:hover {
          background-color: var(--el-fill-color-lighter);
          margin: 0 -16px;
          padding: 12px 16px;
          border-radius: 4px;
        }

        .news-title {
          font-size: 14px;
          color: var(--el-text-color-primary);
          margin-bottom: 4px;
          line-height: 1.4;
        }

        .news-time {
          font-size: 12px;
          color: var(--el-text-color-placeholder);
        }
      }
    }

    .news-footer {
      text-align: center;
      margin-top: 16px;
    }
  }

  .tips-card {
    .tip-item {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px 0;
      font-size: 14px;
      color: var(--el-text-color-regular);

      .tip-icon {
        color: var(--el-color-primary);
      }
    }
  }

  .favorites-card {
    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .empty-favorites {
      text-align: center;
      padding: 20px 0;
    }

    .favorites-list {
      .favorite-item {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 12px 0;
        border-bottom: 1px solid var(--el-border-color-lighter);
        cursor: pointer;
        transition: background-color $duration-base $ease-in-out;

        &:hover {
          background-color: var(--el-fill-color-lighter);
          margin: 0 -16px;
          padding: 12px 16px;
          border-radius: 6px;
        }

        &:last-child {
          border-bottom: none;
        }

        .stock-info {
          .stock-code {
            font-weight: 600;
            font-size: 14px;
            color: var(--el-text-color-primary);
          }

          .stock-name {
            font-size: 12px;
            color: var(--el-text-color-regular);
            margin-top: 2px;
          }
        }

        .stock-price {
          text-align: right;

          .current-price {
            font-weight: 600;
            font-size: 14px;
            color: var(--el-text-color-primary);
          }

          .change-percent {
            font-size: 12px;
            margin-top: 2px;

            &.price-up {
              color: $danger;
            }

            &.price-down {
              color: $success;
            }

            &.price-neutral {
              color: var(--el-text-color-regular);
            }
          }
        }
      }
    }

    .favorites-footer {
      text-align: center;
      padding-top: 12px;
      border-top: 1px solid var(--el-border-color-lighter);
      margin-top: 12px;
    }
  }

  .paper-trading-card {
    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .paper-account-info {
      display: flex;
      flex-direction: column;
      gap: 16px;

      .account-section {
        border: 1px solid var(--el-border-color-lighter);
        border-radius: 8px;
        padding: 12px;
        background-color: var(--el-fill-color-blank);

        .account-section-title {
          font-size: 14px;
          font-weight: 600;
          color: var(--el-text-color-primary);
          margin-bottom: 12px;
          padding-bottom: 8px;
          border-bottom: 1px solid var(--el-border-color-lighter);
        }
      }

      .account-item {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 8px 0;

        .account-label {
          font-size: 13px;
          color: var(--el-text-color-regular);
        }

        .account-value {
          font-size: 15px;
          font-weight: 600;
          color: var(--el-text-color-primary);

          &.primary {
            color: var(--el-color-primary);
            font-size: 16px;
          }

          &.price-up {
            color: $danger;
          }

          &.price-down {
            color: $success;
          }

          &.price-neutral {
            color: var(--el-text-color-regular);
          }
        }
      }
    }

    .empty-state {
      text-align: center;
      padding: 20px 0;

      .empty-icon {
        font-size: 48px;
        color: var(--el-text-color-placeholder);
        margin-bottom: 12px;
      }

      p {
        color: var(--el-text-color-secondary);
        margin-bottom: 16px;
      }
    }
  }
  
  .multi-source-sync {
    @media (max-width: 768px) {
      :deep(.el-card__header) {
        padding: 12px 14px;
      }
      
      :deep(.el-card__body) {
        padding: 12px 14px;
      }
    }
  }
}

// 响应式设计
@media (max-width: 768px) {
  .dashboard {
    padding: 12px;  // 减少整体内边距
    
    .welcome-section {
      flex-direction: column;
      text-align: center;
      gap: 14px;

      padding: 14px;

      .welcome-content {
        .welcome-title {
          font-size: 18px;
          line-height: 1.25;
          gap: 10px;
        }

        .welcome-subtitle {
          font-size: 12px;
          display: -webkit-box;
          line-clamp: 2;
          -webkit-line-clamp: 2;
          -webkit-box-orient: vertical;
          overflow: hidden;
        }
      }

      .welcome-actions {
        justify-content: center;
        width: 100%;
        gap: 10px;

        :deep(.el-button) {
          flex: 1;
          min-width: 0;
          height: 40px;
          padding: 0 12px;
          font-size: 14px;
        }
      }
    }

    // 数据概览区域 - 移动端保持 2列布局
    .data-overview-section {
      grid-template-columns: repeat(2, 1fr);
      gap: 10px;
      margin: var(--ta-dashboard-gap) 0;

      .overview-card {
        flex-direction: column;
        align-items: flex-start;
        padding: 12px;
        gap: 8px;

        .card-icon {
          width: 36px;
          height: 36px;
          font-size: 18px;
        }

        .card-content {
          .card-label {
            font-size: 11px;
            margin-bottom: 2px;
          }

          .card-value {
            font-size: 18px;

            .card-total {
              font-size: 11px;
            }
          }
        }
      }
    }

    .main-content {
      row-gap: var(--ta-dashboard-gap);
      margin-left: -4px !important;  // 减少行间距
      margin-right: -4px !important;
    }

    // 移动端单列布局
    .main-content-grid {
      grid-template-columns: 1fr;
    }

    .quick-actions-card {
      :deep(.el-card__header) {
        padding: 12px 14px;
        font-size: 14px;  // 缩小标题
      }

      :deep(.el-card__body) {
        padding: 12px 14px;
      }

      .quick-actions {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 10px;
      }

      .action-item {
        flex-direction: column;
        align-items: flex-start;
        gap: 6px;
        padding: 10px;
        min-height: 84px;

        .action-icon {
          width: 32px;
          height: 32px;
          border-radius: 10px;
          font-size: 18px;
        }

        .action-content {
          h3 {
            font-size: 13px;
          }

          p {
            font-size: 12px;
            line-height: 1.35;
            opacity: 0.78;
          }
        }

        .action-arrow {
          display: none;
        }
      }
    }

    .recent-analyses-card {
      :deep(.el-card__header) {
        padding: 12px 14px;
        font-size: 14px;
      }

      :deep(.el-card__body) {
        padding: 10px 12px;
      }

      // 移动端隐藏表格，显示时间线
      .desktop-table {
        display: none !important;
      }
      
      .mobile-timeline {
        display: block;
        padding: 8px 0;
        
        .timeline-item {
          position: relative;
          padding-left: 32px;
          padding-bottom: 20px;
          cursor: pointer;
          transition: all 0.3s ease;
          
          &:last-child {
            padding-bottom: 0;
            
            .timeline-line {
              display: none;
            }
          }
          
          &:hover {
            .timeline-content {
              background-color: var(--el-fill-color-light);
              transform: translateX(4px);
            }
          }
          
          .timeline-dot {
            position: absolute;
            left: 0;
            top: 4px;
            width: 12px;
            height: 12px;
            border-radius: 50%;
            border: 2px solid var(--el-border-color);
            background-color: var(--el-bg-color);
            z-index: 2;
            transition: all 0.3s ease;
            
            &.status-completed {
              background-color: var(--el-color-success);
              border-color: var(--el-color-success);
              box-shadow: 0 0 8px var(--el-color-success-light-3);
            }
            
            &.status-processing {
              background-color: var(--el-color-warning);
              border-color: var(--el-color-warning);
              animation: pulse 2s ease-in-out infinite;
            }
            
            &.status-failed {
              background-color: var(--el-color-danger);
              border-color: var(--el-color-danger);
              box-shadow: 0 0 8px var(--el-color-danger-light-3);
            }
            
            &.status-pending {
              background-color: var(--el-color-info-light-5);
              border-color: var(--el-color-info);
            }
          }
          
          .timeline-line {
            position: absolute;
            left: 5px;
            top: 16px;
            bottom: -20px;
            width: 2px;
            background-color: var(--el-border-color-lighter);
            z-index: 1;
          }
          
          .timeline-content {
            background-color: var(--el-fill-color-blank);
            border: 1px solid var(--el-border-color-lighter);
            border-radius: 8px;
            padding: 12px;
            transition: all 0.3s ease;
            
            .task-header {
              display: flex;
              justify-content: space-between;
              align-items: flex-start;
              margin-bottom: 8px;
              
              .task-info {
                flex: 1;
                display: flex;
                flex-direction: column;
                gap: 4px;
                
                .stock-code {
                  font-size: 14px;
                  font-weight: 600;
                  color: var(--el-text-color-primary);
                }
                
                .stock-name {
                  font-size: 12px;
                  color: var(--el-text-color-regular);
                }
              }
            }
            
            .task-time {
              display: flex;
              align-items: center;
              gap: 4px;
              font-size: 12px;
              color: var(--el-text-color-secondary);
              margin-bottom: 10px;
              
              .el-icon {
                font-size: 14px;
              }
            }
            
            .task-actions {
              display: flex;
              gap: 8px;
              
              .el-button {
                flex: 1;
                margin: 0;
              }
            }
          }
        }
      }

      :deep(.el-table) {
        font-size: 12px;
      }

      :deep(.el-table th.el-table__cell) {
        padding: 8px 0;
      }

      :deep(.el-table td.el-table__cell) {
        padding: 8px 0;
      }

      :deep(.el-table .cell) {
        padding-left: 8px;
        padding-right: 8px;
      }

      :deep(.el-button) {
        padding: 0 4px;
        font-size: 12px;
      }
      
      .table-footer {
        margin-top: 12px;
        
        :deep(.el-button) {
          font-size: 13px;
        }
      }
    }
    
    .market-news-card {
      :deep(.el-card__header) {
        padding: 12px 14px;
        font-size: 14px;
      }
      
      :deep(.el-card__body) {
        padding: 12px 14px;
      }
      
      .news-list {
        .news-item {
          padding: 10px 0;
          
          &:hover {
            margin: 0 -14px;
            padding: 10px 14px;
          }
          
          .news-title {
            font-size: 13px;
          }
          
          .news-time {
            font-size: 11px;
          }
        }
      }
      
      .empty-state {
        padding: 16px 0;
        
        .empty-icon {
          font-size: 36px;
        }
        
        p {
          font-size: 13px;
        }
      }
    }
    
    .favorites-card {
      :deep(.el-card__header) {
        padding: 12px 14px;
        font-size: 14px;
      }
      
      :deep(.el-card__body) {
        padding: 12px 14px;
      }
      
      .favorites-list {
        .favorite-item {
          padding: 10px 0;
          
          &:hover {
            margin: 0 -14px;
            padding: 10px 14px;
          }
          
          .stock-info {
            .stock-code {
              font-size: 13px;
            }
            
            .stock-name {
              font-size: 11px;
            }
          }
          
          .stock-price {
            .current-price {
              font-size: 13px;
            }
            
            .change-percent {
              font-size: 11px;
            }
          }
        }
      }
      
      .favorites-footer {
        padding-top: 10px;
        margin-top: 10px;
        
        :deep(.el-button) {
          font-size: 13px;
        }
      }
    }
    
    .paper-trading-card {
      :deep(.el-card__header) {
        padding: 12px 14px;
        font-size: 14px;
      }
      
      :deep(.el-card__body) {
        padding: 12px 14px;
      }
      
      .paper-account-info {
        gap: 12px;
        
        .account-section {
          padding: 10px;
          
          .account-section-title {
            font-size: 13px;
            margin-bottom: 10px;
            padding-bottom: 6px;
          }
        }
        
        .account-item {
          padding: 6px 0;
          
          .account-label {
            font-size: 12px;
          }
          
          .account-value {
            font-size: 14px;
            
            &.primary {
              font-size: 15px;
            }
          }
        }
      }
      
      .empty-state {
        padding: 16px 0;
        
        .empty-icon {
          font-size: 36px;
        }
        
        p {
          font-size: 13px;
        }
      }
    }
  }
}

// 脉冲动画
@keyframes pulse {
  0%, 100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.7;
    transform: scale(1.1);
  }
}
</style>
