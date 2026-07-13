<template>
  <div class="news-analysis-detail">
    <!-- 加载状态 -->
    <div v-if="loading" class="loading-container">
      <el-icon class="is-loading"><Loading /></el-icon>
      <p>加载中...</p>
    </div>

    <!-- 内容区 -->
    <div v-else-if="detail" class="content">
      <!-- 统计信息 -->
      <div class="statistics-section">
        <div class="stat-card">
          <div class="stat-label">总新闻数</div>
          <div class="stat-value">{{ statistics?.total || 0 }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">筛选后</div>
          <div class="stat-value">{{ statistics?.filtered || 0 }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">平均得分</div>
          <div class="stat-value">{{ statistics?.avgScore?.toFixed(1) || 0 }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">分析时间</div>
          <div class="stat-value">{{ formatDate(detail.analyzed_at) }}</div>
        </div>
      </div>

      <!-- 筛选器 -->
      <div class="filters-section">
        <el-select
          v-model="filters.industry"
          placeholder="按行业筛选"
          clearable
          class="filter-select"
        >
          <el-option label="全部行业" value="" />
          <el-option
            v-for="industry in industries"
            :key="industry"
            :label="industry"
            :value="industry"
          />
        </el-select>

        <el-select
          v-model="filters.sentiment"
          placeholder="按情绪筛选"
          clearable
          class="filter-select"
        >
          <el-option
            v-for="item in sentiments"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>

        <el-input
          v-model="filters.keyword"
          placeholder="搜索关键词"
          clearable
          class="filter-input"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-button @click="resetFilters">重置</el-button>
      </div>

      <!-- 排序器 -->
      <div class="sort-section">
        <span class="sort-label">排序：</span>
        <el-radio-group v-model="sortBy" size="small">
          <el-radio-button value="composite_score">综合得分</el-radio-button>
          <el-radio-button value="semantic_score">语义相关</el-radio-button>
          <el-radio-button value="time_score">时间权重</el-radio-button>
          <el-radio-button value="heat_score">新闻热度</el-radio-button>
        </el-radio-group>
        <el-radio-group v-model="sortOrder" size="small" class="sort-order">
          <el-radio-button value="desc">降序</el-radio-button>
          <el-radio-button value="asc">升序</el-radio-button>
        </el-radio-group>
      </div>

      <!-- 新闻列表 -->
      <div class="news-list">
        <div
          v-for="(news, index) in sortedNews"
          :key="index"
          class="news-card"
        >
          <!-- 新闻标题和基本信息 -->
          <div class="news-header">
            <a :href="news.url" target="_blank" class="news-title">
              {{ news.title }}
            </a>
            <div class="news-meta">
              <span class="platform">{{ news.platform_name }}</span>
              <span class="time">{{ formatDate(news.published_at) }}</span>
            </div>
          </div>

          <!-- 得分信息 -->
          <div class="scores">
            <div class="score-item">
              <span class="score-label">综合得分</span>
              <span class="score-value primary">{{ news.composite_score.toFixed(1) }}</span>
            </div>
            <div class="score-item">
              <span class="score-label">语义</span>
              <span class="score-value">{{ news.semantic_score.toFixed(1) }}</span>
            </div>
            <div class="score-item">
              <span class="score-label">时间</span>
              <span class="score-value">{{ news.time_score.toFixed(1) }}</span>
            </div>
            <div class="score-item">
              <span class="score-label">热度</span>
              <span class="score-value">{{ news.heat_score.toFixed(1) }}</span>
            </div>
          </div>

          <!-- 最终结论 -->
          <div class="conclusion">
            <div class="conclusion-item">
              <span class="label">行业：</span>
              <span class="value">{{ news.final_conclusion.industry }}</span>
            </div>
            <div class="conclusion-item">
              <span class="label">事件类型：</span>
              <span class="value">{{ news.final_conclusion.event_type }}</span>
            </div>
            <div class="conclusion-item">
              <span class="label">风险等级：</span>
              <span class="value" :class="getRiskClass(news.final_conclusion.risk_level)">
                {{ news.final_conclusion.risk_level }}
              </span>
            </div>
            <div class="conclusion-item">
              <span class="label">情绪：</span>
              <span class="value" :class="getSentimentClass(news.final_conclusion.sentiment)">
                {{ getSentimentLabel(news.final_conclusion.sentiment) }}
              </span>
            </div>
          </div>

          <!-- 分析过程（可展开） -->
          <el-collapse class="analysis-rounds">
            <el-collapse-item title="查看分析过程" name="1">
              <div
                v-for="(round, roundIndex) in news.analysis_rounds"
                :key="roundIndex"
                class="round"
              >
                <h4>第 {{ round.round }} 轮分析</h4>
                
                <div class="analyst-result">
                  <h5>市场分析师</h5>
                  <pre>{{ JSON.stringify(round.market_analyst, null, 2) }}</pre>
                </div>
                
                <div class="analyst-result">
                  <h5>情绪分析师</h5>
                  <pre>{{ JSON.stringify(round.sentiment_analyst, null, 2) }}</pre>
                </div>
              </div>
            </el-collapse-item>
          </el-collapse>
        </div>

        <!-- 空状态 -->
        <div v-if="sortedNews.length === 0" class="empty-state">
          <el-icon><DocumentDelete /></el-icon>
          <p>没有符合条件的新闻</p>
        </div>
      </div>
    </div>

    <!-- 错误状态 -->
    <div v-else class="error-state">
      <el-icon><WarningFilled /></el-icon>
      <p>加载失败</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useNewsAnalysis } from '@/composables/useNewsAnalysis'
import { Loading, Search, DocumentDelete, WarningFilled } from '@element-plus/icons-vue'

const route = useRoute()
const analysisId = route.params.analysisId as string

const {
  loading,
  detail,
  filters,
  sortBy,
  sortOrder,
  sortedNews,
  statistics,
  industries,
  sentiments,
  loadNewsAnalysis,
  resetFilters
} = useNewsAnalysis()

onMounted(() => {
  loadNewsAnalysis(analysisId)
})

/**
 * 格式化日期
 */
const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

/**
 * 获取风险等级样式类
 */
const getRiskClass = (risk: string) => {
  const riskMap: Record<string, string> = {
    '高': 'risk-high',
    '中': 'risk-medium',
    '低': 'risk-low'
  }
  return riskMap[risk] || ''
}

/**
 * 获取情绪样式类
 */
const getSentimentClass = (sentiment: string) => {
  const sentimentMap: Record<string, string> = {
    'positive': 'sentiment-positive',
    'neutral': 'sentiment-neutral',
    'negative': 'sentiment-negative'
  }
  return sentimentMap[sentiment] || ''
}

/**
 * 获取情绪标签
 */
const getSentimentLabel = (sentiment: string) => {
  const labelMap: Record<string, string> = {
    'positive': '积极',
    'neutral': '中性',
    'negative': '消极'
  }
  return labelMap[sentiment] || sentiment
}
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';
@import '@/styles/mixins/responsive';

.news-analysis-detail {
  padding: var(--layout-padding);
  background: $clay-bg-light;
  min-height: 100vh;
  
  html.dark & {
    background: $clay-bg-dark;
  }
  
  @include mobile {
    padding: var(--layout-padding-mobile);
  }
}

.loading-container,
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  color: $clay-text-secondary-light;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
  
  .el-icon {
    font-size: 48px;
    margin-bottom: 16px;
  }
  
  p {
    font-size: 16px;
  }
}

.content {
  max-width: 1200px;
  margin: 0 auto;
}

// 统计信息
.statistics-section {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
  margin-bottom: 24px;
  
  @include mobile {
    grid-template-columns: repeat(2, 1fr);
    gap: 12px;
  }
}

.stat-card {
  @include clay-card(20px, $clay-radius-lg);
  text-align: center;
  
  .stat-label {
    font-size: 14px;
    color: $clay-text-secondary-light;
    margin-bottom: 8px;
    
    html.dark & {
      color: $clay-text-secondary-dark;
    }
  }
  
  .stat-value {
    font-size: 24px;
    font-weight: 600;
    color: $clay-text-primary-light;
    
    html.dark & {
      color: $clay-text-primary-dark;
    }
  }
}

// 筛选器
.filters-section {
  @include clay-card(20px, $clay-radius-lg);
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
  
  @include mobile {
    flex-direction: column;
  }
  
  .filter-select,
  .filter-input {
    flex: 1;
  }
}

// 排序器
.sort-section {
  @include clay-card(16px, $clay-radius-base);
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 24px;
  
  @include mobile {
    flex-direction: column;
    align-items: flex-start;
  }
  
  .sort-label {
    font-size: 14px;
    color: $clay-text-secondary-light;
    
    html.dark & {
      color: $clay-text-secondary-dark;
    }
  }
  
  .sort-order {
    margin-left: auto;
    
    @include mobile {
      margin-left: 0;
    }
  }
}

// 新闻列表
.news-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.news-card {
  @include clay-card(20px, $clay-radius-lg);
  
  .news-header {
    margin-bottom: 16px;
    
    .news-title {
      display: block;
      font-size: 16px;
      font-weight: 600;
      color: $clay-text-primary-light;
      text-decoration: none;
      margin-bottom: 8px;
      
      html.dark & {
        color: $clay-text-primary-dark;
      }
      
      &:hover {
        color: $clay-primary;
      }
    }
    
    .news-meta {
      display: flex;
      gap: 12px;
      font-size: 13px;
      color: $clay-text-tertiary-light;
      
      html.dark & {
        color: $clay-text-tertiary-dark;
      }
    }
  }
  
  .scores {
    display: flex;
    gap: 16px;
    margin-bottom: 16px;
    padding: 12px;
    background: rgba(0, 0, 0, 0.02);
    border-radius: $clay-radius-base;
    
    html.dark & {
      background: rgba(255, 255, 255, 0.03);
    }
    
    @include mobile {
      flex-wrap: wrap;
      gap: 12px;
    }
    
    .score-item {
      display: flex;
      flex-direction: column;
      align-items: center;
      
      .score-label {
        font-size: 12px;
        color: $clay-text-tertiary-light;
        margin-bottom: 4px;
        
        html.dark & {
          color: $clay-text-tertiary-dark;
        }
      }
      
      .score-value {
        font-size: 18px;
        font-weight: 600;
        color: $clay-text-primary-light;
        
        html.dark & {
          color: $clay-text-primary-dark;
        }
        
        &.primary {
          color: $clay-primary;
        }
      }
    }
  }
  
  .conclusion {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px;
    margin-bottom: 16px;
    
    @include mobile {
      grid-template-columns: 1fr;
    }
    
    .conclusion-item {
      font-size: 14px;
      
      .label {
        color: $clay-text-secondary-light;
        
        html.dark & {
          color: $clay-text-secondary-dark;
        }
      }
      
      .value {
        color: $clay-text-primary-light;
        font-weight: 500;
        
        html.dark & {
          color: $clay-text-primary-dark;
        }
        
        &.risk-high {
          color: #f56c6c;
        }
        
        &.risk-medium {
          color: #e6a23c;
        }
        
        &.risk-low {
          color: #67c23a;
        }
        
        &.sentiment-positive {
          color: #67c23a;
        }
        
        &.sentiment-neutral {
          color: #909399;
        }
        
        &.sentiment-negative {
          color: #f56c6c;
        }
      }
    }
  }
  
  .analysis-rounds {
    border: none;
    
    .round {
      margin-bottom: 16px;
      
      h4 {
        font-size: 14px;
        font-weight: 600;
        color: $clay-text-primary-light;
        margin-bottom: 12px;
        
        html.dark & {
          color: $clay-text-primary-dark;
        }
      }
      
      .analyst-result {
        margin-bottom: 12px;
        
        h5 {
          font-size: 13px;
          font-weight: 500;
          color: $clay-text-secondary-light;
          margin-bottom: 8px;
          
          html.dark & {
            color: $clay-text-secondary-dark;
          }
        }
        
        pre {
          font-size: 12px;
          color: $clay-text-primary-light;
          background: rgba(0, 0, 0, 0.02);
          padding: 12px;
          border-radius: $clay-radius-base;
          overflow-x: auto;
          
          html.dark & {
            color: $clay-text-primary-dark;
            background: rgba(255, 255, 255, 0.03);
          }
        }
      }
    }
  }
}

.empty-state {
  @include clay-card(40px, $clay-radius-lg);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 300px;
  color: $clay-text-secondary-light;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
  
  .el-icon {
    font-size: 48px;
    margin-bottom: 16px;
  }
  
  p {
    font-size: 16px;
  }
}
</style>
