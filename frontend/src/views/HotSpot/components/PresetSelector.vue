<template>
  <div class="preset-selector">
    <h3>预设策略</h3>
    <p class="description">快速应用预设的权重配置</p>
    
    <div class="presets">
      <div
        v-for="preset in presets"
        :key="preset.id"
        class="preset-card"
        :class="{ active: currentPreset === preset.id }"
        @click="handleApplyPreset(preset.id)"
      >
        <div class="preset-header">
          <span class="preset-name">{{ preset.name }}</span>
          <el-icon v-if="currentPreset === preset.id" class="check-icon">
            <Check />
          </el-icon>
        </div>
        <p class="preset-description">{{ preset.description }}</p>
        
        <div class="preset-weights">
          <div class="weight-item">
            <span class="label">舆情</span>
            <span class="value">{{ preset.config.sentiment_weight }}%</span>
          </div>
          <div class="weight-item">
            <span class="label">技术</span>
            <span class="value">{{ preset.config.technical_weight }}%</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Check } from '@element-plus/icons-vue'
import type { Preset } from '@/types/hotSpot'

interface Props {
  presets: Preset[]
  currentPreset?: string
}

interface Emits {
  (e: 'apply-preset', presetId: string): void
}

defineProps<Props>()
const emit = defineEmits<Emits>()

const handleApplyPreset = (presetId: string) => {
  emit('apply-preset', presetId)
}
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.preset-selector {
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

.presets {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.preset-card {
  @include clay-card(16px, $clay-radius-base);
  cursor: pointer;
  transition: all 0.3s ease;
  border: 2px solid transparent;
  
  &:hover {
    transform: translateY(-2px);
    box-shadow: $clay-shadow-raised-lg;
  }
  
  &.active {
    border-color: $clay-primary;
    box-shadow: $clay-shadow-raised-lg;
  }
}

.preset-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  
  .preset-name {
    font-size: 15px;
    font-weight: 600;
    color: $clay-text-primary-light;
    
    html.dark & {
      color: $clay-text-primary-dark;
    }
  }
  
  .check-icon {
    color: $clay-primary;
    font-size: 18px;
  }
}

.preset-description {
  font-size: 13px;
  color: $clay-text-secondary-light;
  margin: 0 0 12px 0;
  
  html.dark & {
    color: $clay-text-secondary-dark;
  }
}

.preset-weights {
  display: flex;
  gap: 16px;
  padding-top: 12px;
  border-top: 1px solid rgba(0, 0, 0, 0.06);
  
  html.dark & {
    border-top-color: rgba(255, 255, 255, 0.06);
  }
  
  .weight-item {
    display: flex;
    align-items: center;
    gap: 8px;
    
    .label {
      font-size: 12px;
      color: $clay-text-tertiary-light;
      
      html.dark & {
        color: $clay-text-tertiary-dark;
      }
    }
    
    .value {
      font-size: 14px;
      font-weight: 600;
      color: $clay-primary;
    }
  }
}
</style>
