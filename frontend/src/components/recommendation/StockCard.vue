<template>
  <div class="stock-card" @click="$emit('click')">
    <!-- 头部：股票代码和名称 -->
    <div class="card-header">
      <div class="stock-info">
        <span class="stock-code">{{ stock.stock_code }}</span>
        <span class="stock-name">{{ stock.stock_name }}</span>
      </div>
      <div class="industry-tags">
        <el-tag v-if="stock.industry" size="small" type="info">{{ stock.industry }}</el-tag>
      </div>
    </div>
    
    <!-- 价格区域 -->
    <div class="price-section">
      <div class="current-price">¥{{ stock.indicators.current_price.toFixed(2) }}</div>
      <div class="price-change" :class="getPriceChangeClass(stock.indicators.price_change)">
        {{ stock.indicators.price_change > 0 ? '+' : '' }}{{ stock.indicators.price_change.toFixed(2) }}%
      </div>
    </div>
    
    <!-- 评分区域 -->
    <div class="rating-section">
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
    
    <!-- 推荐理由 -->
    <div class="reason-section">
      <div class="reason-title">推荐理由：</div>
      <ul class="reason-list">
        <li v-for="(reason, index) in reasons" :key="index">{{ reason }}</li>
      </ul>
      <!-- 🔥 数据日期标注 -->
      <div v-if="stock.indicators?.data_date" class="data-date">
        数据截至: {{ stock.indicators.data_date }}
      </div>
    </div>
    
    <!-- 查看详情按钮 -->
    <div class="action-section">
      <el-button type="primary" size="small" @click.stop="$emit('detail')">
        查看详情
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { StarFilled } from '@element-plus/icons-vue'
import type { Recommendation } from '@/types/recommendation'

// Props
const props = defineProps<{
  stock: Recommendation
}>()

// Emits
defineEmits<{
  click: []
  detail: []
}>()

// 计算星级评分（根据综合评分转换）
const starRating = computed(() => {
  const score = props.stock?.score?.total_score
  if (!score) {
    console.warn('⚠️ 评分数据缺失:', props.stock)
    return 0
  }
  
  let rating = 1
  if (score >= 90) rating = 5
  else if (score >= 80) rating = 4
  else if (score >= 70) rating = 3
  else if (score >= 60) rating = 2
  
  console.log('星级评分:', {
    stock_code: props.stock.stock_code,
    total_score: score,
    rating: rating
  })
  
  return rating
})

// 生成推荐理由列表
const reasons = computed(() => {
  const reasonList: string[] = []
  
  // 技术面
  if (props.stock.score_details?.macd && props.stock.score_details.macd.score >= 70) {
    reasonList.push(`技术面：${props.stock.score_details.macd.reason}`)
  } else if (props.stock.score_details?.rsi && props.stock.score_details.rsi.score >= 70) {
    reasonList.push(`技术面：${props.stock.score_details.rsi.reason}`)
  }
  
  // 基本面（如果有）
  // TODO: 等后端提供基本面数据后添加
  
  // 市场热度（如果有）
  if (props.stock.score_details?.volume && props.stock.score_details.volume.score >= 70) {
    reasonList.push(`市场热度：${props.stock.score_details.volume.reason}`)
  }
  
  // 如果没有理由，使用推荐摘要
  if (reasonList.length === 0 && props.stock.recommendation_summary) {
    reasonList.push(props.stock.recommendation_summary)
  }
  
  return reasonList.slice(0, 3) // 最多显示3条
})

// 获取推荐等级类型
const getRecommendationLevelType = (level: string) => {
  const typeMap: Record<string, string> = {
    '强烈推荐': 'danger',
    '推荐': 'success',
    '持有': 'warning',
    '不推荐': 'info'
  }
  return typeMap[level] || 'info'
}

// 获取涨跌幅样式类
const getPriceChangeClass = (change: number) => {
  if (change > 0) return 'price-up'
  if (change < 0) return 'price-down'
  return 'price-neutral'
}
</script>

<style scoped lang="scss">
// 导入设计系统
@import '@/styles/variables/colors';
@import '@/styles/variables/shadows';
@import '@/styles/variables/animations';
@import '@/styles/mixins/responsive';

.stock-card {
  background: $light-card-bg;
  border: 1px solid $light-border-color;
  border-radius: 12px;
  padding: 20px;
  cursor: pointer;
  transition: all $transition-hover $ease-out;
  box-shadow: $card-shadow;
  
  &:hover {
    transform: translateY(-4px);
    box-shadow: $card-shadow-hover;
    border-color: $primary-start;
  }
  
  @include mobile {
    padding: 16px;
  }
  
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 16px;
    
    .stock-info {
      display: flex;
      flex-direction: column;
      gap: 4px;
      
      .stock-code {
        font-size: 16px;
        font-weight: 700;
        color: $light-text-primary;
        
        @include mobile {
          font-size: 15px;
        }
      }
      
      .stock-name {
        font-size: 14px;
        color: $light-text-secondary;
        
        @include mobile {
          font-size: 13px;
        }
      }
    }
    
    .industry-tags {
      display: flex;
      gap: 4px;
      flex-wrap: wrap;
    }
  }
  
  .price-section {
    text-align: center;
    padding: 16px 0;
    border-top: 1px solid $light-border-color;
    border-bottom: 1px solid $light-border-color;
    margin-bottom: 16px;
    
    @include mobile {
      padding: 12px 0;
    }
    
    .current-price {
      font-size: 32px;
      font-weight: 700;
      color: $light-text-primary;
      line-height: 1;
      margin-bottom: 8px;
      
      @include mobile {
        font-size: 28px;
      }
    }
    
    .price-change {
      font-size: 18px;
      font-weight: 600;
      
      @include mobile {
        font-size: 16px;
      }
      
      &.price-up {
        color: $danger;
      }
      
      &.price-down {
        color: $success;
      }
      
      &.price-neutral {
        color: $light-text-secondary;
      }
    }
  }
  
  .rating-section {
    display: flex;
    justify-content: center;
    align-items: center;
    margin-bottom: 16px;
    
    .stars {
      display: flex;
      gap: 4px;
      
      .star-icon {
        font-size: 20px;
        color: $light-border-color !important;
        transition: color $transition-hover $ease-out;
        
        @include mobile {
          font-size: 18px;
        }
        
        &.filled {
          color: $warning !important;
        }
      }
    }
  }
  
  .reason-section {
    margin-bottom: 16px;
    
    .reason-title {
      font-size: 13px;
      font-weight: 600;
      color: $light-text-secondary;
      margin-bottom: 8px;
      
      @include mobile {
        font-size: 12px;
      }
    }
    
    .reason-list {
      margin: 0;
      padding-left: 20px;
      
      li {
        font-size: 13px;
        color: $light-text-tertiary;
        line-height: 1.6;
        margin-bottom: 4px;
        
        @include mobile {
          font-size: 12px;
        }
        
        &:last-child {
          margin-bottom: 0;
        }
      }
    }
    
    .data-date {
      margin-top: 12px;
      padding-top: 12px;
      border-top: 1px solid $light-border-color;
      font-size: 12px;
      color: $light-text-tertiary;
      text-align: center;
      
      @include mobile {
        margin-top: 10px;
        padding-top: 10px;
        font-size: 11px;
      }
    }
  }
  
  .action-section {
    display: flex;
    justify-content: center;
    
    .el-button {
      width: 100%;
    }
  }
}

// 暗色主题适配
html.dark {
  .stock-card {
    background: $dark-card-bg;
    border-color: $dark-border-color;
    backdrop-filter: blur(10px);
    
    &:hover {
      box-shadow: $glow-primary;
    }
    
    .card-header {
      .stock-info {
        .stock-code {
          color: $dark-text-primary;
        }
        
        .stock-name {
          color: $dark-text-secondary;
        }
      }
    }
    
    .price-section {
      border-top-color: $dark-border-color;
      border-bottom-color: $dark-border-color;
      
      .current-price {
        color: $dark-text-primary;
      }
      
      .price-change {
        &.price-neutral {
          color: $dark-text-secondary;
        }
      }
    }
    
    .rating-section {
      .stars {
        .star-icon {
          color: $dark-border-color !important;
          
          &.filled {
            color: $warning !important;
          }
        }
      }
    }
    
    .reason-section {
      .reason-title {
        color: $dark-text-secondary;
      }
      
      .reason-list {
        li {
          color: $dark-text-tertiary;
        }
      }
      
      .data-date {
        border-top-color: $dark-border-color;
        color: $dark-text-tertiary;
      }
    }
  }
}
</style>
