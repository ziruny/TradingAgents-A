<template>
  <div class="recommendation-detail">
    <!-- 基本信息 -->
    <el-card class="info-card" shadow="never">
      <template #header>
        <span class="card-title">基本信息</span>
      </template>
      
      <el-descriptions :column="3" border>
        <el-descriptions-item label="股票代码">
          {{ stock.stock_code }}
        </el-descriptions-item>
        <el-descriptions-item label="股票名称">
          {{ stock.stock_name }}
        </el-descriptions-item>
        <el-descriptions-item label="市场类型">
          {{ stock.market_type }}
        </el-descriptions-item>
        <el-descriptions-item label="当前价格">
          <span class="price">¥{{ stock.indicators.current_price.toFixed(2) }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="涨跌幅">
          <span :class="getPriceChangeClass(stock.indicators.price_change)">
            {{ stock.indicators.price_change > 0 ? '+' : '' }}{{ stock.indicators.price_change.toFixed(2) }}%
          </span>
        </el-descriptions-item>
        <el-descriptions-item label="成交量比率">
          {{ stock.indicators.volume_ratio.toFixed(2) }}
        </el-descriptions-item>
        <el-descriptions-item label="分析时间" :span="3">
          {{ formatDateTime(stock.analysis_date) }}
        </el-descriptions-item>
      </el-descriptions>
    </el-card>

    <!-- 评分信息 -->
    <el-card class="score-card" shadow="never">
      <template #header>
        <div class="card-header">
          <span class="card-title">技术分析评分</span>
          <div class="stars">
            <el-icon 
              v-for="i in 5" 
              :key="i" 
              :class="{ 'filled': i <= starRating }"
              class="star-icon"
            >
              <StarFilled />
            </el-icon>
          </div>
        </div>
      </template>
      
      <div class="score-section">
        <!-- 综合评分和分析摘要 -->
        <div class="summary-and-score">
          <div class="score-circle">
            <el-progress 
              type="circle" 
              :percentage="stock.score.total_score"
              :width="120"
              :stroke-width="10"
              :color="getScoreColor(stock.score.total_score)"
            >
              <template #default="{ percentage }">
                <div class="score-content">
                  <div class="score-value">{{ percentage }}</div>
                  <div class="score-label">综合评分</div>
                </div>
              </template>
            </el-progress>
          </div>
          
          <div v-if="stock.recommendation_summary" class="summary-content">
            <div class="summary-title">分析摘要</div>
            <div class="summary-text">{{ stock.recommendation_summary }}</div>
          </div>
        </div>
        
        <!-- 详细评分 -->
        <div class="score-details">
          <div v-if="stock.score_details?.macd" class="score-item">
            <div class="score-item-header">
              <span class="score-item-label">MACD 趋势</span>
              <span class="score-item-value">{{ stock.score_details.macd.score.toFixed(0) }}</span>
            </div>
            <el-progress 
              :percentage="stock.score_details.macd.score" 
              :color="getProgressColor(stock.score_details.macd.score)"
              :stroke-width="8"
              :show-text="false"
            />
            <div class="score-item-reason">{{ stock.score_details.macd.reason }}</div>
          </div>
          
          <div v-if="stock.score_details?.rsi" class="score-item">
            <div class="score-item-header">
              <span class="score-item-label">RSI 强弱</span>
              <span class="score-item-value">{{ stock.score_details.rsi.score.toFixed(0) }}</span>
            </div>
            <el-progress 
              :percentage="stock.score_details.rsi.score" 
              :color="getProgressColor(stock.score_details.rsi.score)"
              :stroke-width="8"
              :show-text="false"
            />
            <div class="score-item-reason">{{ stock.score_details.rsi.reason }}</div>
          </div>
          
          <div v-if="stock.score_details?.kdj" class="score-item">
            <div class="score-item-header">
              <span class="score-item-label">KDJ 超买超卖</span>
              <span class="score-item-value">{{ stock.score_details.kdj.score.toFixed(0) }}</span>
            </div>
            <el-progress 
              :percentage="stock.score_details.kdj.score" 
              :color="getProgressColor(stock.score_details.kdj.score)"
              :stroke-width="8"
              :show-text="false"
            />
            <div class="score-item-reason">{{ stock.score_details.kdj.reason }}</div>
          </div>
          
          <div v-if="stock.score_details?.ma" class="score-item">
            <div class="score-item-header">
              <span class="score-item-label">均线系统</span>
              <span class="score-item-value">{{ stock.score_details.ma.score.toFixed(0) }}</span>
            </div>
            <el-progress 
              :percentage="stock.score_details.ma.score" 
              :color="getProgressColor(stock.score_details.ma.score)"
              :stroke-width="8"
              :show-text="false"
            />
            <div class="score-item-reason">{{ stock.score_details.ma.reason }}</div>
          </div>
          
          <div v-if="stock.score_details?.volume" class="score-item">
            <div class="score-item-header">
              <span class="score-item-label">成交量能</span>
              <span class="score-item-value">{{ stock.score_details.volume.score.toFixed(0) }}</span>
            </div>
            <el-progress 
              :percentage="stock.score_details.volume.score" 
              :color="getProgressColor(stock.score_details.volume.score)"
              :stroke-width="8"
              :show-text="false"
            />
            <div class="score-item-reason">{{ stock.score_details.volume.reason }}</div>
          </div>
        </div>
      </div>
      
      <!-- 推荐理由 -->
      <!-- 已移到圆圈旁边 -->
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { formatDateTime } from '@/utils/date'
import type { Recommendation } from '@/types/recommendation'
import { StarFilled } from '@element-plus/icons-vue'

// Props
const props = defineProps<{
  stock: Recommendation
}>()

// 计算星级评分
const starRating = computed(() => {
  const score = props.stock?.score?.total_score
  if (!score) return 0
  
  if (score >= 90) return 5
  if (score >= 80) return 4
  if (score >= 70) return 3
  if (score >= 60) return 2
  return 1
})

// 根据分数计算星级（通用函数）
const getStarRating = (score: number) => {
  if (score >= 90) return 5
  if (score >= 80) return 4
  if (score >= 70) return 3
  if (score >= 60) return 2
  return 1
}

// 获取评分颜色
const getScoreColor = (score: number) => {
  if (score >= 80) return '#67C23A'
  if (score >= 70) return '#E6A23C'
  if (score >= 60) return '#F56C6C'
  return '#909399'
}

// 获取进度条颜色（渐变）
const getProgressColor = (score: number) => {
  if (score >= 80) {
    return [
      { color: '#67C23A', percentage: 100 },
      { color: '#85ce61', percentage: 0 }
    ]
  }
  if (score >= 70) {
    return [
      { color: '#E6A23C', percentage: 100 },
      { color: '#ebb563', percentage: 0 }
    ]
  }
  if (score >= 60) {
    return [
      { color: '#F56C6C', percentage: 100 },
      { color: '#f78989', percentage: 0 }
    ]
  }
  return [
    { color: '#909399', percentage: 100 },
    { color: '#a6a9ad', percentage: 0 }
  ]
}

// 获取涨跌幅样式类
const getPriceChangeClass = (change: number) => {
  if (change > 0) return 'price-up'
  if (change < 0) return 'price-down'
  return 'price-neutral'
}

// 组件挂载时打印调试信息
onMounted(() => {
  console.log('=== 推荐详情组件挂载 ===')
  console.log('股票数据:', props.stock)
  console.log('评分数据:', props.stock.score)
  console.log('评分详情:', props.stock.score_details)
  
  if (props.stock.score_details) {
    console.log('MACD评分:', props.stock.score_details.macd)
    console.log('RSI评分:', props.stock.score_details.rsi)
    console.log('KDJ评分:', props.stock.score_details.kdj)
    console.log('MA评分:', props.stock.score_details.ma)
    console.log('Volume评分:', props.stock.score_details.volume)
  } else {
    console.warn('⚠️ score_details 不存在！')
  }
})
</script>

<style scoped lang="scss">
// 导入设计系统
@import '@/styles/variables/colors';
@import '@/styles/variables/shadows';
@import '@/styles/variables/animations';
@import '@/styles/mixins/responsive';

.recommendation-detail {
  .el-card {
    margin-bottom: 20px;
    box-shadow: $card-shadow;
    transition: box-shadow $transition-hover $ease-out;
    
    &:hover {
      box-shadow: $card-shadow-hover;
    }
    
    &:last-child {
      margin-bottom: 0;
    }
  }
  
  .card-title {
    font-size: 16px;
    font-weight: 600;
    color: $light-text-primary;
    
    @include mobile {
      font-size: 15px;
    }
  }
  
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    
    .stars {
      display: flex;
      gap: 6px;
      
      .star-icon {
        font-size: 24px;
        color: $light-border-color !important;
        transition: color $transition-hover $ease-out;
        
        @include mobile {
          font-size: 20px;
        }
        
        &.filled {
          color: $warning !important;
        }
      }
    }
  }
  
  .price {
    font-weight: 600;
    font-size: 16px;
    color: $light-text-primary;
  }
  
  .price-up {
    color: $danger;
    font-weight: 600;
  }
  
  .price-down {
    color: $success;
    font-weight: 600;
  }
  
  .price-neutral {
    color: $light-text-secondary;
  }
  
  .score-section {
    display: flex;
    flex-direction: column;
    gap: 20px;
    
    @include mobile-tablet {
      gap: 16px;
    }
    
    // 综合评分和摘要区域
    .summary-and-score {
      display: flex;
      gap: 24px;
      align-items: center;
      padding: 20px;
      background: linear-gradient(135deg, $light-bg-secondary 0%, rgba(64, 158, 255, 0.03) 100%);
      border-radius: 12px;
      
      @include mobile {
        flex-direction: column;
        gap: 16px;
        padding: 16px;
      }
      
      .score-circle {
        flex-shrink: 0;
        
        .score-content {
          text-align: center;
          
          .score-value {
            font-size: 28px;
            font-weight: 700;
            color: $light-text-primary;
            line-height: 1;
          }
          
          .score-label {
            font-size: 12px;
            color: $light-text-secondary;
            margin-top: 4px;
          }
        }
      }
      
      .summary-content {
        flex: 1;
        
        .summary-title {
          font-size: 14px;
          font-weight: 600;
          color: $light-text-primary;
          margin-bottom: 8px;
        }
        
        .summary-text {
          font-size: 14px;
          line-height: 1.8;
          color: $light-text-secondary;
          
          @include mobile {
            font-size: 13px;
          }
        }
      }
    }
    
    // 详细评分区域
    .score-details {
      display: flex;
      flex-direction: column;
      gap: 6px;
      
      @include mobile {
        gap: 4px;
      }
      
      .score-item {
        padding: 6px;
        background-color: $light-bg-secondary;
        border-radius: 6px;
        transition: all $transition-hover $ease-out;
        
        &:hover {
          background-color: rgba(64, 158, 255, 0.05);
          transform: translateX(2px);
        }
        
        .score-item-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 4px;
          
          .score-item-label {
            font-size: 11px;
            font-weight: 600;
            color: $light-text-primary;
            
            @include mobile {
              font-size: 10px;
            }
          }
          
          .score-item-value {
            font-size: 13px;
            font-weight: 700;
            color: $primary-start;
            
            @include mobile {
              font-size: 12px;
            }
          }
        }
        
        :deep(.el-progress) {
          margin-bottom: 4px;
          
          .el-progress-bar__outer {
            height: 6px !important;
          }
        }
        
        .score-item-reason {
          margin-top: 4px;
          font-size: 10px;
          color: $light-text-tertiary;
          line-height: 1.3;
          padding-left: 4px;
          border-left: 2px solid $primary-start;
          
          @include mobile {
            font-size: 9px;
            margin-top: 3px;
          }
        }
      }
    }
  }
  
  .indicator-group {
    margin-bottom: 20px;
    
    &:last-child {
      margin-bottom: 0;
    }
    
    h4 {
      margin: 0 0 12px 0;
      font-size: 14px;
      font-weight: 600;
      color: $light-text-secondary;
    }
  }
}

// 暗色主题适配
html.dark {
  .recommendation-detail {
    .card-title {
      color: $dark-text-primary;
    }
    
    .price {
      color: $dark-text-primary;
    }
    
    .price-neutral {
      color: $dark-text-secondary;
    }
    
    .score-section {
      .summary-and-score {
        background: linear-gradient(135deg, $dark-bg-secondary 0%, rgba(64, 158, 255, 0.05) 100%);
        
        .score-circle {
          .score-content {
            .score-value {
              color: $dark-text-primary;
            }
            
            .score-label {
              color: $dark-text-secondary;
            }
          }
        }
        
        .summary-content {
          .summary-title {
            color: $dark-text-primary;
          }
          
          .summary-text {
            color: $dark-text-secondary;
          }
        }
      }
      
      .score-details {
        .score-item {
          background-color: $dark-bg-secondary;
          
          &:hover {
            background-color: rgba(64, 158, 255, 0.08);
          }
          
          .score-item-header {
            .score-item-label {
              color: $dark-text-primary;
            }
            
            .score-item-value {
              color: $primary-end;
            }
          }
          
          .score-item-reason {
            color: $dark-text-tertiary;
            border-left-color: $primary-end;
          }
        }
      }
    }
    
    .card-header {
      .stars {
        .star-icon {
          color: $dark-border-color !important;
          
          &.filled {
            color: $warning !important;
          }
        }
      }
    }
    
    .indicator-group {
      h4 {
        color: $dark-text-secondary;
      }
    }
  }
}
</style>
