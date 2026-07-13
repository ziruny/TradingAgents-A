<template>
  <div class="model-config-component">
    <!-- AI模型配置 -->
    <div class="config-section">
      <h4 class="config-title">AI模型配置</h4>
      <div class="model-config">
        <div class="model-item">
          <div class="model-label">
            <span>分析模型</span>
            <el-tooltip content="所有分析阶段共用，深度决策自动启用推理" placement="top">
              <el-icon class="help-icon"><InfoFilled /></el-icon>
            </el-tooltip>
          </div>
          <el-select v-model="localModel" size="small" style="width: 100%" filterable @change="onModelChange">
            <el-option
              v-for="model in availableModelsFiltered"
              :key="`${model.provider}/${model.model_name}`"
              :label="model.model_display_name || model.model_name"
              :value="`${model.provider}::${model.model_name}`"
            >
              <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px;">
                <span style="flex: 1;">{{ model.model_display_name || model.model_name }}</span>
                <div style="display: flex; align-items: center; gap: 4px;">
                  <span style="font-size: 12px; color: #909399;">{{ model.provider }}</span>
                </div>
              </div>
            </el-option>
          </el-select>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { InfoFilled } from '@element-plus/icons-vue'

interface Props {
  model: string
  availableModels: any[]
  analysisDepth?: string | number
}

const props = withDefaults(defineProps<Props>(), {
  analysisDepth: '标准'
})

const emit = defineEmits<{
  'update:model': [value: string]
}>()

const localModel = ref(props.model)

const availableModelsFiltered = computed(() => {
  return props.availableModels.filter((m: any) => m.supports_tool_calling)
})

watch(() => props.model, (newVal) => {
  localModel.value = newVal
})

const onModelChange = (value: string) => {
  emit('update:model', value)
}


</script>

<style lang="scss" scoped>
.model-config-component {
  .config-section {
    margin-bottom: 24px;

    &:last-child {
      margin-bottom: 0;
    }

    .config-title {
      font-size: 14px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      margin: 0 0 12px 0;
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .model-config {
      .model-item {
        margin-bottom: 16px;

        &:last-child {
          margin-bottom: 0;
        }

        .model-label {
          display: flex;
          align-items: center;
          justify-content: space-between;
          margin-bottom: 8px;
          font-size: 13px;
          color: var(--el-text-color-regular);

          .help-icon {
            color: #9ca3af;
            cursor: help;
          }
        }
      }
    }
  }
}
</style>

