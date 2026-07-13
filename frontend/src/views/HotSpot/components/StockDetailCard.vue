<template>
  <div class="stock-detail-card">
    <!-- 头部 -->
    <div class="card-header">
      <div class="stock-info">
        <h4>{{ stock.stock_name }}</h4>
        <span class="stock-code">{{ stock.stock_code }}</span>
      </div>
      
      <div class="score-badge" :class="scoreClass">
        <span class="score">{{ stock.composite.score.toFixed(1) }}</span>
        <span class="level">{{ stock.composite.recommendation_level }}</span>
      </div>
    </div>
    
    <!-- 评分贡献 -->
    <div class="contributions">
      <div class="contribution-item">
        <span class="label">舆情贡献</span>
        <span class="value">{{ stock.composite.sentiment_contribution.toFixed(1) }}</span>
      </div>
      <div class="contribution-item">
        <span class="label">技术贡献</span>
        <span class="value">{{ stock.composite.technical_contribution.toFixed(1) }}</span>
      </div>
    </div>
    
    <!-- 智能研判按钮 -->
    <div class="action-bar">
      <el-button
        type="primary"
        size="small"
        @click="handleAnalyze"
      >
        <el-icon><TrendCharts /></el-icon>
        智能投研
      </el-button>
    </div>

    <!-- 详细信息（可展开） -->
    <el-collapse v-model="activeNames" class="details">
      <!-- 舆情分析 -->
      <el-collapse-item name="sentiment">
        <template #title>
          <div class="section-title">
            <el-icon><TrendCharts /></el-icon>
            <span>舆情分析</span>
          </div>
        </template>
        
        <div class="section-content">
          <div class="info-row">
            <span class="label">舆情得分</span>
            <span class="value">{{ stock.sentiment.score.toFixed(1) }}</span>
          </div>
          <div class="info-row">
            <span class="label">新闻数量</span>
            <span class="value">{{ stock.sentiment.news_count }}</span>
          </div>
          <div class="info-row">
            <span class="label">摘要</span>
            <span class="value">{{ stock.sentiment.summary }}</span>
          </div>
          <div v-if="stock.sentiment.keywords.length > 0" class="keywords">
            <el-tag
              v-for="keyword in stock.sentiment.keywords"
              :key="keyword"
              size="small"
            >
              {{ keyword }}
            </el-tag>
          </div>
        </div>
      </el-collapse-item>
      
      <!-- 技术分析 -->
      <el-collapse-item name="technical">
        <template #title>
          <div class="section-title">
            <el-icon><DataAnalysis /></el-icon>
            <span>技术分析</span>
          </div>
        </template>
        
        <div class="section-content">
          <div class="info-row">
            <span class="label">技术得分</span>
            <span class="value">{{ stock.technical.score.toFixed(1) }}</span>
          </div>
          <div class="info-row">
            <span class="label">数据日期</span>
            <span class="value">{{ stock.technical.data_date || 'N/A' }}</span>
          </div>
          <div class="info-row">
            <span class="label">摘要</span>
            <span class="value">{{ stock.technical.summary }}</span>
          </div>
        </div>
      </el-collapse-item>
    </el-collapse>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { TrendCharts, DataAnalysis } from '@element-plus/icons-vue'
import type { HotSpotStock } from '@/types/hotSpot'

interface Props {
  stock: HotSpotStock
}

const props = defineProps<Props>()
const router = useRouter()

const activeNames = ref<string[]>([])

const scoreClass = computed(() => {
  const score = props.stock.composite.score
  if (score >= 90) return 'excellent'
  if (score >= 80) return 'good'
  if (score >= 70) return 'normal'
  if (score >= 60) return 'fair'
  return 'poor'
})

const handleAnalyze = () => {
  router.push({
    path: '/research-assistant',
    query: { code: props.stock.stock_code }
  })
}
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.stock-detail-card {
  @include clay-card(20px, $clay-radius-lg);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  
  .stock-info {
    display: flex;
    align-items: center;
    gap: 12px;
    
    h4 {
      font-size: 18px;
      font-weight: 600;
      color: $clay-text-primary-light;
      margin: 0;
      
      html.dark & {
        color: $clay-text-primary-dark;
      }
    }
    
    .stock-code {
      font-size: 14px;
      color: $clay-text-secondary-light;
      
      html.dark & {
        color: $clay-text-secondary-dark;
      }
    }
  }
  
  .score-badge {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 8px 16px;
    border-radius: $clay-radius-base;
    
    &.excellent {
      background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
    }
    
    &.good {
      background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
    }
    
    &.normal {
      background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
    }
    
    &.fair {
      background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
    }
    
    &.poor {
      background: linear-gradient(135deg, #a8edea 0%, #fed6e3 100%);
    }
    
    .score {
      font-size: 24px;
      font-weight: 700;
      color: white;
      line-height: 1;
    }
    
    .level {
      font-size: 12px;
      color: white;
      opacity: 0.9;
      margin-top: 4px;
    }
  }
}

.action-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.contributions {
  display: flex;
  gap: 24px;
  padding: 16px;
  background: rgba(0, 0, 0, 0.02);
  border-radius: $clay-radius-base;
  margin-bottom: 16px;
  
  html.dark & {
    background: rgba(255, 255, 255, 0.03);
  }
  
  .contribution-item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    
    .label {
      font-size: 12px;
      color: $clay-text-tertiary-light;
      
      html.dark & {
        color: $clay-text-tertiary-dark;
      }
    }
    
    .value {
      font-size: 16px;
      font-weight: 600;
      color: $clay-primary;
    }
  }
}

.details {
  border: none;
  
  :deep(.el-collapse-item__header) {
    background: transparent;
    border: none;
    padding: 12px 0;
  }
  
  :deep(.el-collapse-item__wrap) {
    background: transparent;
    border: none;
  }
  
  :deep(.el-collapse-item__content) {
    padding: 0 0 16px 0;
  }
}

.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
  color: $clay-text-primary-light;
  
  html.dark & {
    color: $clay-text-primary-dark;
  }
}

.section-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
  
  .info-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    
    .label {
      font-size: 13px;
      color: $clay-text-secondary-light;
      
      html.dark & {
        color: $clay-text-secondary-dark;
      }
    }
    
    .value {
      font-size: 14px;
      color: $clay-text-primary-light;
      
      html.dark & {
        color: $clay-text-primary-dark;
      }
    }
  }
  
  .keywords {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 8px;
  }
}
</style>
