<template>
  <el-dialog
    :model-value="visible"
    :title="isEdit ? '编辑大模型配置' : '添加大模型配置'"
    width="600px"
    @update:model-value="handleVisibleChange"
    @close="handleClose"
  >
    <el-form
      ref="formRef"
      :model="formData"
      :rules="rules"
      label-width="120px"
    >
      <!-- 基础配置 -->
      <el-form-item label="供应商" prop="provider">
        <div style="display: flex; gap: 8px; align-items: flex-start; width: 100%;">
          <el-select
            v-model="formData.provider"
            placeholder="选择供应商"
            @change="handleProviderChange"
            :loading="providersLoading"
            style="flex: 1; min-width: 0;"
          >
            <el-option
              v-for="provider in availableProviders"
              :key="provider.name"
              :label="provider.display_name"
              :value="provider.name"
            />
          </el-select>
          <el-button
            :icon="Refresh"
            :loading="providersLoading"
            @click="() => loadProviders(true)"
            title="刷新供应商列表"
          />
        </div>
        <div class="form-tip">
          如果没有找到需要的供应商，请先在"厂家管理"中添加，然后点击刷新按钮
        </div>
      </el-form-item>

      <el-form-item label="选择模型" v-if="modelOptions.length > 0">
        <el-select
          v-model="selectedModelKey"
          placeholder="从列表中选择模型"
          filterable
          clearable
          @change="handleModelSelect"
        >
          <el-option
            v-for="model in modelOptions"
            :key="model.value"
            :label="model.label"
            :value="model.value"
          >
            <div style="display: flex; flex-direction: column;">
              <span>{{ model.label }}</span>
              <span style="font-size: 12px; color: var(--el-text-color-regular);">代码: {{ model.value }}</span>
            </div>
          </el-option>
        </el-select>
        <div class="form-tip">
          💡 从列表中选择模型，会自动填充下方的显示名称和模型代码
        </div>
      </el-form-item>

      <el-form-item label="模型显示名称" prop="model_display_name">
        <el-input
          v-model="formData.model_display_name"
          placeholder="输入模型的显示名称，如：Qwen3系列Flash模型 - 快速经济"
        />
        <div class="form-tip">
          💡 用于在界面上显示的友好名称
        </div>
      </el-form-item>

      <el-form-item label="模型代码" prop="model_name">
        <el-input
          v-model="formData.model_name"
          placeholder="输入模型的API调用代码，如：qwen-turbo"
        />
        <div class="form-tip">
          💡 实际调用API时使用的模型标识符
        </div>
      </el-form-item>

      <el-form-item label="API基础URL" prop="api_base">
        <el-input
          v-model="formData.api_base"
          placeholder="可选，自定义API端点（留空使用厂家默认地址）"
        />
        <div class="form-tip">
          💡 通常无需填写，系统会自动使用厂商配置的默认地址。仅在使用代理、自建服务或不同区域端点时需要自定义。
          <br />
          API密钥和分析参数（temperature、max_tokens等）已在厂家配置和分析参数配置中设置。
        </div>
      </el-form-item>

      <!-- 高级设置 -->
      <el-divider content-position="left">高级设置</el-divider>

      <el-form-item label="启用模型">
        <el-switch v-model="formData.enabled" />
      </el-form-item>

      <el-form-item label="优先级" prop="priority">
        <el-input-number
          v-model="formData.priority"
          :min="0"
          :max="100"
        />
        <span class="ml-2 text-gray-500">数值越大优先级越高</span>
      </el-form-item>

      <el-form-item label="模型类别" prop="model_category">
        <el-input
          v-model="formData.model_category"
          placeholder="可选，用于OpenRouter等分类"
        />
      </el-form-item>

      <el-form-item label="描述" prop="description">
        <el-input
          v-model="formData.description"
          type="textarea"
          :rows="3"
          placeholder="可选，配置描述"
        />
      </el-form-item>

      <el-form-item label="工具调用" prop="supports_tool_calling" required>
        <el-switch v-model="formData.supports_tool_calling" />
        <span class="ml-2 text-gray-500">模型需要支持函数调用以获取股票数据</span>
      </el-form-item>
    </el-form>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">取消</el-button>
        <el-button type="primary" @click="handleSubmit" :loading="loading">
          {{ isEdit ? '更新' : '添加' }}
        </el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { configApi, type LLMProvider, type LLMConfig, validateLLMConfig } from '@/api/config'

// Props
interface Props {
  visible: boolean
  config?: LLMConfig | null
}

const props = withDefaults(defineProps<Props>(), {
  config: null
})

// Emits
const emit = defineEmits<{
  'update:visible': [value: boolean]
  'success': []
}>()

// Refs
const formRef = ref<FormInstance>()
const loading = ref(false)
const providersLoading = ref(false)
const availableProviders = ref<LLMProvider[]>([])

// 🆕 默认定时任务模型相关

// Computed
const isEdit = computed(() => !!props.config)

// 表单数据（已删除参数字段：max_tokens, temperature, timeout, retry_times）
const defaultFormData = {
  provider: '',
  model_name: '',
  model_display_name: '',
  api_base: '',
  enabled: true,
  priority: 0,
  model_category: '',
  description: '',
  supports_tool_calling: true
}

const formData = ref({ ...defaultFormData })

// 用于跟踪当前选择的模型（用于下拉列表）
const selectedModelKey = ref<string>('')

// 表单验证规则（已删除参数字段的验证）
const rules: FormRules = {
  provider: [{ required: true, message: '请选择供应商', trigger: 'change' }],
  model_name: [{ required: true, message: '请输入模型名称', trigger: 'blur' }],
  priority: [{ required: true, message: '请输入优先级', trigger: 'blur' }]
}

// 模型选项
const modelOptions = ref<Array<{ label: string; value: string }>>([])

// 从后端获取的模型目录（包含完整信息）
interface ModelInfo {
  name: string
  display_name: string
  description?: string
  context_length?: number
  max_tokens?: number
  is_deprecated?: boolean
  release_date?: string
  capabilities?: string[]
}

const modelCatalog = ref<Record<string, Array<ModelInfo>>>({})

// 加载模型目录
const loadModelCatalog = async () => {
  try {
    const catalog = await configApi.getModelCatalog()
    // 转换为 provider -> models 的映射
    const catalogMap: Record<string, Array<ModelInfo>> = {}
    catalog.forEach(item => {
      catalogMap[item.provider] = item.models
    })
    modelCatalog.value = catalogMap
    console.log('✅ 模型目录加载成功:', Object.keys(catalogMap))
  } catch (error) {
    console.error('❌ 加载模型目录失败:', error)
    ElMessage.warning('加载模型列表失败，将使用默认列表')
    // 失败时使用空目录，允许用户手动输入
    modelCatalog.value = {}
  }
}

// 根据供应商获取模型选项
const getModelOptions = (provider: string) => {
  // 优先从后端获取的目录中查找
  const models = modelCatalog.value[provider]
  if (models && models.length > 0) {
    return models.map(m => ({
      label: m.display_name,
      value: m.name
    }))
  }

  // 如果后端没有数据，返回空数组（允许用户手动输入）
  return []
}

// 根据供应商和模型名称获取模型详细信息
const getModelInfo = (provider: string, modelName: string): ModelInfo | null => {
  const models = modelCatalog.value[provider]
  if (!models) return null

  return models.find(m => m.name === modelName) || null
}

// 处理供应商变更
const handleProviderChange = async (provider: string) => {
  // 获取模型选项（如果没有则重新加载）
  modelOptions.value = getModelOptions(provider)

  if (modelOptions.value.length === 0) {
    await loadModelCatalog()
    modelOptions.value = getModelOptions(provider)
  }

  // 清空表单
  Object.assign(formData.value, {
    model_name: ''
  })
}

// 处理从下拉列表选择模型
const handleModelSelect = (modelCode: string) => {
  if (!modelCode) {
    selectedModelKey.value = ''
    return
  }

  const selectedModel = modelOptions.value.find(m => m.value === modelCode)
  if (!selectedModel) return

  // 自动填充模型信息
  formData.value.model_name = selectedModel.value
  formData.value.model_display_name = selectedModel.label

  const modelInfo = getModelInfo(formData.value.provider, modelCode)
  if (modelInfo) {
    ElMessage.success('已自动填充模型信息')
  } else {
    ElMessage.success('已填充模型名称')
  }
}

// 监听配置变化
watch(
  () => props.config,
  (config) => {
    if (config) {
      // 编辑模式：先使用默认值，再用配置覆盖
      formData.value = {
        ...defaultFormData,
        ...config,
        // 确保显示名称正确加载
        model_display_name: config.model_display_name || '',
        // 🔄 平滑迁移：将旧配置转换为新配置
        ...migrateOldConfig(config)
      }
      modelOptions.value = getModelOptions(config.provider)

      // 如果有 model_name，尝试在下拉列表中选中它
      if (config.model_name) {
        selectedModelKey.value = config.model_name
      }

      console.log('📝 编辑模式加载配置:', formData.value)
    } else {
      formData.value = { ...defaultFormData }
      modelOptions.value = getModelOptions('dashscope')
      selectedModelKey.value = ''
    }
  },
  { immediate: true }
)

// 🔄 平滑迁移函数：将旧配置转换为新配置
const migrateOldConfig = (config: any) => {
  const migrated: any = {}

  // 2. 如果已经有新字段，直接使用
  if ('supports_tool_calling' in config) {
    migrated.supports_tool_calling = config.supports_tool_calling
  } else if ('features' in config) {
    // 从 features 推断 supports_tool_calling
    const features = config.features || []
    migrated.supports_tool_calling = features.includes('tool_calling')
    console.log('🔄 迁移 features', features, '-> supports_tool_calling:', migrated.supports_tool_calling)
  }

  return migrated
}

// 监听visible变化
watch(
  () => props.visible,
  async (visible) => {
    if (visible) {
      // 对话框打开时刷新供应商列表和模型目录，确保显示最新数据
      await Promise.all([
        loadProviders(),
        loadModelCatalog(),
      ])

      // 加载默认模型配置

      if (props.config) {
        // 编辑模式：先使用默认值，再用配置覆盖
        formData.value = {
          ...defaultFormData,
          ...props.config,
          // 确保显示名称正确加载
          model_display_name: props.config.model_display_name || '',
          // 🔄 平滑迁移：将旧配置转换为新配置
          ...migrateOldConfig(props.config)
        }
        modelOptions.value = getModelOptions(props.config.provider)

        // 如果有 model_name，尝试在下拉列表中选中它
        if (props.config.model_name) {
          selectedModelKey.value = props.config.model_name
        }

        console.log('📝 对话框打开，加载配置:', formData.value)
      } else {
        // 新增模式：使用默认值
        formData.value = { ...defaultFormData }
        // 如果有供应商，加载其模型列表
        if (formData.value.provider) {
          modelOptions.value = getModelOptions(formData.value.provider)
        } else {
          modelOptions.value = []
        }
        selectedModelKey.value = ''
      }
    }
  }
)

// 处理可见性变化
const handleVisibleChange = (value: boolean) => {
  emit('update:visible', value)
}

// 处理关闭
const handleClose = () => {
  emit('update:visible', false)
  formRef.value?.resetFields()
}

// 处理提交
const handleSubmit = async () => {
  if (!formRef.value) return

  try {
    await formRef.value.validate()

    // 验证配置数据
    const errors = validateLLMConfig(formData.value)
    if (errors.length > 0) {
      ElMessage.error(`配置验证失败: ${errors.join(', ')}`)
      return
    }

    loading.value = true

    // 准备提交数据，移除api_key字段（由后端从厂家配置获取）
    const submitData = { ...formData.value }
    // 使用类型安全的方式移除api_key字段（如果存在的话）
    if ('api_key' in submitData) {
      delete (submitData as any).api_key  // 不发送api_key，让后端从厂家配置获取
    }

    console.log('🚀 提交大模型配置:', submitData)

    // 调用API
    await configApi.updateLLMConfig(submitData)

    ElMessage.success(isEdit.value ? '模型配置更新成功' : '模型配置添加成功')
    emit('success')
    handleClose()
  } catch (error) {
    console.error('❌ 提交大模型配置失败:', error)
    ElMessage.error(isEdit.value ? '模型配置更新失败' : '模型配置添加失败')
  } finally {
    loading.value = false
  }
}

// 加载可用的厂家列表
const loadProviders = async (showSuccessMessage = false) => {
  providersLoading.value = true
  try {
    const providers = await configApi.getLLMProviders()
    // 只显示启用的厂家
    availableProviders.value = providers.filter(p => p.is_active)
    console.log('✅ 加载厂家列表成功:', availableProviders.value.length)

    if (showSuccessMessage) {
      ElMessage.success(`已刷新供应商列表，共 ${availableProviders.value.length} 个启用的供应商`)
    }

    // 如果是新增模式且没有选择供应商，默认选择第一个
    if (!isEdit.value && !formData.value.provider && availableProviders.value.length > 0) {
      formData.value.provider = availableProviders.value[0].name
      await handleProviderChange(formData.value.provider)
    }
  } catch (error) {
    console.error('❌ 加载厂家列表失败:', error)
    ElMessage.error('加载厂家列表失败')
  } finally {
    providersLoading.value = false
  }
}

// 组件挂载时加载厂家数据和模型目录
onMounted(() => {
  loadProviders()
  loadModelCatalog()
})

</script>

<style lang="scss" scoped>
.dialog-footer {
  text-align: right;
}

.ml-2 {
  margin-left: 8px;
}

.text-gray-500 {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.form-tip {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
  margin-top: 4px;
}

:deep(.el-select-dropdown__item) {
  height: auto;
  line-height: 1.5;
  padding: 8px 20px;

  span {
    display: inline-block;
  }
}
</style>
