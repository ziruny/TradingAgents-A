<template>
  <div class="theory-weights-config">
    <div class="header">
      <h3>技术分析理论权重</h3>
      <el-tag :type="isValid ? 'success' : 'warning'">
        {{ validationMessage }}
      </el-tag>
    </div>
    
    <p class="description">调整各技术分析理论的权重，总和必须为100%</p>
    
    <div class="weights-list">
      <div
        v-for="theory in theories"
        :key="theory.id"
        class="weight-item"
      >
        <div class="theory-info">
          <span class="theory-name">{{ theory.name }}</span>
          <span class="theory-description">{{ theory.description }}</span>
        </div>
        
        <div class="weight-control">
          <el-slider
            :model-value="weights[theory.id] || 0"
            :min="0"
            :max="100"
            :step="5"
            :show-tooltip="true"
            :format-tooltip="(val: number) => `${val}%`"
            @update:model-value="(val) => handleWeightChange(theory.id, val)"
          />
          
          <el-input-number
            :model-value="weights[theory.id] || 0"
            :min="0"
            :max="100"
            :step="5"
            size="small"
            controls-position="right"
            @update:model-value="(val) => handleWeightChange(theory.id, val)"
          />
        </div>
      </div>
    </div>
    
    <div class="actions">
      <el-button size="small" @click="handleReset">
        重置为平均
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { Theory } from '@/types/hotSpot'

interface Props {
  weights: Record<string, number>
  theories: Theory[]
}

interface Emits {
  (e: 'update:weights', weights: Record<string, number>): void
  (e: 'weight-changed', theoryId: string): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const weightsSum = computed(() => {
  return Object.values(props.weights).reduce((sum, weight) => sum + weight, 0)
})

const isValid = computed(() => weightsSum.value === 100)

const validationMessage = computed(() => {
  const sum = weightsSum.value
  if (sum === 100) {
    return '总和: 100%'
  } else if (sum < 100) {
    return `总和: ${sum}% (还差${100 - sum}%)`
  } else {
    return `总和: ${sum}% (超出${sum - 100}%)`
  }
})

const handleWeightChange = (theoryId: string, value: number | number[] | undefined) => {
  // 处理可能的数组或 undefined 值
  let numValue: number
  if (Array.isArray(value)) {
    numValue = value[0] || 0
  } else if (value === undefined || value === null) {
    numValue = 0
  } else {
    numValue = value
  }
  
  const newWeights = { ...props.weights, [theoryId]: numValue }
  emit('update:weights', newWeights)
  emit('weight-changed', theoryId)
}

const handleReset = () => {
  const enabledTheories = props.theories.filter(t => t.enabled)
  const count = enabledTheories.length
  
  if (count === 0) return
  
  const baseWeight = Math.floor(100 / count)
  const remainder = 100 - baseWeight * count
  
  const newWeights: Record<string, number> = {}
  enabledTheories.forEach((theory, index) => {
    newWeights[theory.id] = baseWeight + (index < remainder ? 1 : 0)
  })
  
  emit('update:weights', newWeights)
}
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.theory-weights-config {
  .header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
    
    h3 {
      font-size: 16px;
      font-weight: 600;
      color: $clay-text-primary-light;
      margin: 0;
      
      html.dark & {
        color: $clay-text-primary-dark;
      }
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

.weights-list {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.weight-item {
  @include clay-card(16px, $clay-radius-base);
  
  .theory-info {
    display: flex;
    flex-direction: column;
    gap: 4px;
    margin-bottom: 12px;
    
    .theory-name {
      font-size: 14px;
      font-weight: 600;
      color: $clay-text-primary-light;
      
      html.dark & {
        color: $clay-text-primary-dark;
      }
    }
    
    .theory-description {
      font-size: 12px;
      color: $clay-text-secondary-light;
      
      html.dark & {
        color: $clay-text-secondary-dark;
      }
    }
  }
  
  .weight-control {
    display: flex;
    align-items: center;
    gap: 16px;
    
    .el-slider {
      flex: 1;
    }
    
    .el-input-number {
      width: 100px;
    }
  }
}

.actions {
  margin-top: 16px;
  text-align: right;
}
</style>
