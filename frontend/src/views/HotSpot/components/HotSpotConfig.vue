<template>
  <div class="hot-spot-config">
    <el-card shadow="never" v-loading="loading">
      <template #header>
        <div class="card-header">
          <span>技术权重配置</span>
          <el-button type="primary" @click="handleSave" :loading="saving" :disabled="!isConfigValid">
            保存配置
          </el-button>
        </div>
      </template>
      
      <div class="config-content">
        <!-- 说明文字 -->
        <div class="info-box">
          <el-icon class="info-icon"><InfoFilled /></el-icon>
          <div class="info-content">
            <p class="info-title">关于热点推送</p>
            <p class="info-text">
              热点推送通过多智能体协作识别市场热点（全局共享），并结合您的技术理论权重配置筛选优质标的。
            </p>
            <p class="info-text" style="margin-top: 8px;">
              <strong>舆情分析：</strong>全局共享，所有用户看到相同的热点行业和事件<br>
              <strong>技术分析：</strong>个性化配置，根据您的技术理论权重筛选股票
            </p>
          </div>
        </div>
        
        <!-- 技术理论权重配置 -->
        <TheoryWeightsConfig
          v-model:weights="theoryWeights"
          :theories="theories"
          @weight-changed="handleTheoryWeightChanged"
        />
        
        <!-- 重置按钮 -->
        <div class="actions">
          <el-button @click="handleReset" style="width: 100%;">
            重置为默认
          </el-button>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { InfoFilled } from '@element-plus/icons-vue'
import { useHotSpotConfig } from '@/composables/useHotSpotConfig'
import { useTheoryWeights } from '@/composables/useTheoryWeights'
import TheoryWeightsConfig from './TheoryWeightsConfig.vue'

interface Emits {
  (e: 'config-saved'): void
}

const emit = defineEmits<Emits>()

const {
  config,
  loading,
  saving,
  isConfigValid,
  loadConfig,
  saveConfig
} = useHotSpotConfig()

const {
  theories,
  weights: theoryWeights,
  isWeightsValid,
  loadTheories,
  setWeights
} = useTheoryWeights()

// 监听表单值变化，实时同步到 config
watch([theoryWeights], () => {
  if (config.value) {
    config.value.theory_weights = { ...theoryWeights.value }
  }
}, { deep: true })

/**
 * 初始化
 */
onMounted(async () => {
  await Promise.all([
    loadTheories(),
    loadConfig()
  ])
  
  // 加载配置后，同步到表单
  if (config.value) {
    syncConfigToForm()
  }
})

/**
 * 同步配置到表单
 */
const syncConfigToForm = () => {
  if (!config.value) return
  
  // 同步理论权重
  if (config.value.theory_weights && Object.keys(config.value.theory_weights).length > 0) {
    setWeights(config.value.theory_weights)
  }
}

/**
 * 理论权重变化（不自动调整）
 */
const handleTheoryWeightChanged = () => {
  // 移除自动调整功能，用户手动调整即可
}

/**
 * 保存配置
 */
const handleSave = async () => {
  // 只有当有权重时才验证总和
  if (Object.keys(theoryWeights.value).length > 0 && !isWeightsValid.value) {
    ElMessage.error('技术理论权重总和必须为100%')
    return
  }
  
  const newConfig = {
    theory_weights: { ...theoryWeights.value }
  }
  
  console.log('📤 保存配置:', JSON.stringify(newConfig, null, 2))
  
  try {
    const success = await saveConfig(newConfig)
    if (success) {
      emit('config-saved')
    }
  } catch (error: any) {
    console.error('❌ 保存配置失败:', error)
    console.error('❌ 错误详情:', error.response?.data)
  }
}

/**
 * 重置为默认
 */
const handleReset = async () => {
  await loadConfig()
  syncConfigToForm()
  ElMessage.success('已重置为默认配置')
}
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';
@import '@/styles/mixins/responsive';

.hot-spot-config {
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 15px;
    font-weight: 600;
    
    @include mobile {
      font-size: 14px;
    }
  }
  
  .config-content {
    display: flex;
    flex-direction: column;
    gap: 24px;
    
    @include mobile {
      gap: 16px;
    }
  }
  
  // 信息提示框
  .info-box {
    display: flex;
    gap: 12px;
    padding: 16px;
    background: rgba(74, 158, 255, 0.08);
    border-radius: $clay-radius-lg;
    border-left: 3px solid $clay-primary;
    
    html.dark & {
      background: rgba(74, 158, 255, 0.12);
    }
    
    @include mobile {
      padding: 12px;
      gap: 10px;
    }
    
    .info-icon {
      flex-shrink: 0;
      font-size: 20px;
      color: $clay-primary;
      margin-top: 2px;
      
      @include mobile {
        font-size: 18px;
      }
    }
    
    .info-content {
      flex: 1;
      
      .info-title {
        font-size: 14px;
        font-weight: 600;
        color: $clay-text-primary-light;
        margin: 0 0 8px 0;
        
        html.dark & {
          color: $clay-text-primary-dark;
        }
        
        @include mobile {
          font-size: 13px;
          margin-bottom: 6px;
        }
      }
      
      .info-text {
        font-size: 13px;
        color: $clay-text-secondary-light;
        margin: 0;
        line-height: 1.6;
        
        html.dark & {
          color: $clay-text-secondary-dark;
        }
        
        @include mobile {
          font-size: 12px;
          line-height: 1.5;
        }
      }
    }
  }
  
  .actions {
    padding-top: 24px;
    border-top: 1px solid rgba(0, 0, 0, 0.06);
    
    html.dark & {
      border-top-color: rgba(255, 255, 255, 0.06);
    }
    
    @include mobile {
      padding-top: 16px;
    }
  }
}
</style>
