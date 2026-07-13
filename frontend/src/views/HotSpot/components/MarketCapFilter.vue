<template>
  <div class="market-cap-filter">
    <h3>市值筛选</h3>
    <p class="description">设置股票市值的筛选范围</p>
    
    <div class="filter-container">
      <!-- 最小市值 -->
      <div class="filter-item">
        <label>最小市值</label>
        <el-input-number
          :model-value="minInBillion"
          :min="0"
          :max="maxInBillion"
          :step="10"
          :precision="0"
          size="default"
          controls-position="right"
          @update:model-value="handleMinChange"
        >
          <template #suffix>亿元</template>
        </el-input-number>
      </div>
      
      <!-- 最大市值 -->
      <div class="filter-item">
        <label>最大市值</label>
        <el-input-number
          :model-value="maxInBillion"
          :min="minInBillion"
          :max="10000"
          :step="10"
          :precision="0"
          size="default"
          controls-position="right"
          @update:model-value="handleMaxChange"
        >
          <template #suffix>亿元</template>
        </el-input-number>
      </div>
    </div>
    
    <!-- 快捷选择 -->
    <div class="quick-select">
      <span class="label">快捷选择：</span>
      <div class="buttons">
        <el-button
          v-for="preset in presets"
          :key="preset.name"
          size="small"
          @click="applyPreset(preset)"
        >
          {{ preset.name }}
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

interface Props {
  min: number  // 单位：元
  max: number  // 单位：元
}

interface Emits {
  (e: 'update:min', value: number): void
  (e: 'update:max', value: number): void
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

// 转换为亿元显示
const minInBillion = computed(() => Math.round(props.min / 100_000_000))
const maxInBillion = computed(() => Math.round(props.max / 100_000_000))

// 快捷预设
const presets = [
  { name: '小盘股', min: 0, max: 50 },
  { name: '中盘股', min: 50, max: 200 },
  { name: '大盘股', min: 200, max: 1000 },
  { name: '超大盘', min: 1000, max: 10000 }
]

const handleMinChange = (value: number) => {
  emit('update:min', value * 100_000_000)
}

const handleMaxChange = (value: number) => {
  emit('update:max', value * 100_000_000)
}

const applyPreset = (preset: { name: string; min: number; max: number }) => {
  emit('update:min', preset.min * 100_000_000)
  emit('update:max', preset.max * 100_000_000)
}
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.market-cap-filter {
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

.filter-container {
  @include clay-card(20px, $clay-radius-base);
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.filter-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
  
  label {
    font-size: 14px;
    font-weight: 500;
    color: $clay-text-primary-light;
    
    html.dark & {
      color: $clay-text-primary-dark;
    }
  }
  
  .el-input-number {
    width: 100%;
  }
}

.quick-select {
  margin-top: 16px;
  
  .label {
    font-size: 13px;
    color: $clay-text-secondary-light;
    margin-bottom: 8px;
    display: block;
    
    html.dark & {
      color: $clay-text-secondary-dark;
    }
  }
  
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
}
</style>
