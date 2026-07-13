<template>
  <el-select
    v-model="localValue"
    :style="{ width }"
    :size="size"
    filterable
    :placeholder="placeholder"
    @change="onChange"
  >
    <el-option
      v-for="model in availableModels"
      :key="`${model.provider}::${model.model_name}`"
      :label="getModelPrimaryLabel(model)"
      :value="`${model.provider}::${model.model_name}`"
    >
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
        <span style="flex:1;">{{ getModelPrimaryLabel(model) }}</span>
        <div style="display:flex;align-items:center;gap:4px;">
          <span style="font-size:12px;color:#909399;">{{ model.provider }}</span>
        </div>
      </div>
    </el-option>
  </el-select>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'

interface Props {
  modelValue: string
  availableModels: any[]
  placeholder?: string
  size?: 'large' | 'default' | 'small'
  width?: string
}

const props = withDefaults(defineProps<Props>(), {
  placeholder: '选择模型',
  size: 'default',
  width: '100%'
})

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const localValue = ref(props.modelValue)

watch(() => props.modelValue, (val) => { localValue.value = val })

const onChange = (val: string) => {
  emit('update:modelValue', val)
}

const getModelPrimaryLabel = (model: any): string => {
  const display = String(model?.model_display_name || '').trim()
  if (display) return display
  const raw = String(model?.model_name || '').trim()
  if (!raw) return ''
  const parts = raw.split('/').filter(Boolean)
  return parts.length ? parts[parts.length - 1] : raw
}


</script>