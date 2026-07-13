<template>
  <div class="sentiment-technical-weights">
    <h3>舆情/技术权重配置</h3>
    <p class="description">调整舆情和技术分析的权重比例，总和必须为100%</p>
    
    <div class="weights-container">
      <!-- 舆情权重 -->
      <div class="weight-section">
        <div class="weight-header">
          <span class="label">舆情权重</span>
          <span class="value">{{ sentimentWeight }}%</span>
        </div>
        
        <el-slider
          :model-value="sentimentWeight"
          :min="0"
          :max="100"
          :step="5"
          :show-tooltip="true"
          :format-tooltip="(val: number) => `${val}%`"
          @update:model-value="handleSentimentChange"
        />
      </div>
      
      <!-- 技术权重 -->
      <div class="weight-section">
        <div class="weight-header">
          <span class="label">技术权重</span>
          <span class="value">{{ technicalWeight }}%</span>
        </div>
        
        <el-slider
          :model-value="technicalWeight"
          :min="0"
          :max="100"
          :step="5"
          :show-tooltip="true"
          :format-tooltip="(val: number) => `${val}%`"
          @update:model-value="handleTechnicalChange"
        />
      </div>
    </div>
    
    <!-- 验证提示 -->
    <div class="validation" :class="{ valid: isValid, invalid: !isValid }">
      <el-icon>
        <component :is="isValid ? 'CircleCheck' : 'Warning'" />
      </el-icon>
      <span>{{ validationMessage }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { CircleCheck, Warning } from '@element-plus/icons-vue'

interface Props {
  sentimentWeight?: number // 改为可选
  technicalWeight?: number // 改为可选
}

interface Emits {
  (e: 'update:sentimentWeight', value: number): void
  (e: 'update:technicalWeight', value: number): void
}

// 使用 withDefaults 提供默认值
const props = withDefaults(defineProps<Props>(), {
  sentimentWeight: 30, // 默认30%
  technicalWeight: 70  // 默认70%
})
const emit = defineEmits<Emits>()

const isValid = computed(() => {
  return props.sentimentWeight + props.technicalWeight === 100
})

const validationMessage = computed(() => {
  const sum = props.sentimentWeight + props.technicalWeight
  if (sum === 100) {
    return '权重配置正确'
  } else if (sum < 100) {
    return `权重总和不足100%，还差${100 - sum}%`
  } else {
    return `权重总和超过100%，超出${sum - 100}%`
  }
})

const handleSentimentChange = (value: number | number[]) => {
  const numValue = Array.isArray(value) ? value[0] : value
  emit('update:sentimentWeight', numValue)
  // 自动调整技术权重
  emit('update:technicalWeight', 100 - numValue)
}

const handleTechnicalChange = (value: number | number[]) => {
  const numValue = Array.isArray(value) ? value[0] : value
  emit('update:technicalWeight', numValue)
  // 自动调整舆情权重
  emit('update:sentimentWeight', 100 - numValue)
}
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.sentiment-technical-weights {
  h3 {
    font-size: 16px;
    font-weight: 600;
    color: $clay-text-primary-light;
    margin: 0 0 8px 0;
    
    html.dark & {
      color: $clay-text-primary-dark;
    }
  }
  
  .description {
    font-size: 13px;
    color: $clay-text-secondary-light;
    margin: 0 0 16px 0;
    
    html.dark & {
      color: $clay-text-secondary-dark;
    }
  }
}

.weights-container {
  @include clay-card(20px, $clay-radius-base);
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.weight-section {
  .weight-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
    
    .label {
      font-size: 14px;
      font-weight: 500;
      color: $clay-text-primary-light;
      
      html.dark & {
        color: $clay-text-primary-dark;
      }
    }
    
    .value {
      font-size: 16px;
      font-weight: 600;
      color: $clay-primary;
    }
  }
}

.validation {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px;
  border-radius: $clay-radius-base;
  font-size: 13px;
  margin-top: 16px;
  
  &.valid {
    background: rgba(103, 194, 58, 0.1);
    color: #67c23a;
    
    html.dark & {
      background: rgba(103, 194, 58, 0.15);
    }
  }
  
  &.invalid {
    background: rgba(230, 162, 60, 0.1);
    color: #e6a23c;
    
    html.dark & {
      background: rgba(230, 162, 60, 0.15);
    }
  }
  
  .el-icon {
    font-size: 16px;
  }
}
</style>
