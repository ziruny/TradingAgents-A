<template>
  <el-card class="analysis-params-config" shadow="never">
    <template #header>
      <div class="card-header">
        <h3>分析参数配置</h3>
        <el-button type="primary" @click="handleSave" :loading="saving">
          <el-icon><Check /></el-icon>
          保存配置
        </el-button>
      </div>
    </template>

    <div v-loading="loading">
      <!-- 说明 -->
      <el-alert
        title="配置说明"
        type="info"
        :closable="false"
        style="margin-bottom: 24px"
      >
        <div style="line-height: 1.8">
          <p>这里统一配置不同分析场景的调用参数，以及多智能体分析的运行策略。</p>
          <p><strong>注意</strong>：模型选择在"系统设置"中配置，这里只配置调用参数和运行时策略。</p>
        </div>
      </el-alert>

      <!-- 参数配置表格 -->
      <el-table :data="paramsList" border style="width: 100%">
        <el-table-column prop="name" label="场景名称" width="180" />
        <el-table-column prop="description" label="说明" width="250" />

        <el-table-column label="温度参数" width="120">
          <template #default="{ row }">
            <el-input-number
              v-model="row.temperature"
              :min="0"
              :max="2"
              :step="0.1"
              :precision="1"
              size="small"
              style="width: 100%"
            />
          </template>
        </el-table-column>

        <el-table-column label="最大Token数" width="130">
          <template #default="{ row }">
            <el-input-number
              v-model="row.max_tokens"
              :min="100"
              :max="10000"
              :step="100"
              size="small"
              style="width: 100%"
            />
          </template>
        </el-table-column>

        <el-table-column label="超时时间(秒)" width="130">
          <template #default="{ row }">
            <el-input-number
              v-model="row.timeout"
              :min="10"
              :max="300"
              :step="10"
              size="small"
              style="width: 100%"
            />
          </template>
        </el-table-column>
      </el-table>

      <el-divider content-position="left">多智能体运行策略</el-divider>

      <el-form label-width="180px" class="runtime-form">
        <el-form-item label="启用历史记忆">
          <el-switch v-model="analysisRuntime.memory_enabled" />
        </el-form-item>

        <el-form-item label="投资辩论轮次">
          <el-input-number
            v-model="analysisRuntime.max_debate_rounds"
            :min="1"
            :max="10"
            :step="1"
          />
        </el-form-item>

        <el-form-item label="风险讨论轮次">
          <el-input-number
            v-model="analysisRuntime.max_risk_discuss_rounds"
            :min="1"
            :max="10"
            :step="1"
          />
        </el-form-item>

        <el-form-item label="启用在线工具">
          <el-switch v-model="analysisRuntime.online_tools" />
        </el-form-item>
      </el-form>

      <!-- 参数说明 -->
      <el-alert
        title="参数说明"
        type="info"
        :closable="false"
        style="margin-top: 20px"
      >
        <ul style="margin: 0; padding-left: 20px; line-height: 1.8">
          <li><strong>温度参数</strong>：控制输出的随机性，0-2之间，越高越随机。建议：分析0.5，舆情0.5，技术0.3</li>
          <li><strong>最大Token数</strong>：控制输出的长度。建议：分析4000，舆情4096，技术2000</li>
          <li><strong>超时时间</strong>：API调用的超时时间。建议：分析60秒，舆情120秒，技术60秒</li>
          <li><strong>历史记忆</strong>：开启后会在研究经理和交易决策中参考历史分析表现，增强自适应能力。</li>
          <li><strong>辩论轮次</strong>：轮次越多，讨论更充分，但整体耗时也会更长。</li>
        </ul>
      </el-alert>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Check } from '@element-plus/icons-vue'
import axios from 'axios'

// 状态
const loading = ref(false)
const saving = ref(false)

interface ParamsItem {
  key: string
  name: string
  description: string
  temperature: number
  max_tokens: number
  timeout: number
}

interface AnalysisRuntime {
  memory_enabled: boolean
  max_debate_rounds: number
  max_risk_discuss_rounds: number
  online_tools: boolean
}

const paramsList = ref<ParamsItem[]>([
  {
    key: 'analysis',
    name: '智能分析',
    description: '用于多智能体分析，快速收集阶段和深度决策阶段统一参数',
    temperature: 0.5,
    max_tokens: 4000,
    timeout: 60,
  },
  {
    key: 'sentiment_analysis',
    name: '舆情分析',
    description: '用于新闻舆情分析',
    temperature: 0.5,
    max_tokens: 4096,
    timeout: 120,
  },
  {
    key: 'technical_analysis',
    name: '技术分析',
    description: '用于技术指标分析',
    temperature: 0.3,
    max_tokens: 2000,
    timeout: 60,
  }
])

const analysisRuntime = ref<AnalysisRuntime>({
  memory_enabled: true,
  max_debate_rounds: 2,
  max_risk_discuss_rounds: 2,
  online_tools: true,
})

// 加载配置
const loadConfig = async () => {
  loading.value = true
  try {
    const res = await axios.get('/api/config/analysis-params')
    if (res.data.success && res.data.data) {
      const data = res.data.data
      paramsList.value.forEach(item => {
        if (data[item.key]) {
          Object.assign(item, data[item.key])
        }
      })

      if (data.analysis) {
        analysisRuntime.value.memory_enabled = data.analysis.memory_enabled ?? analysisRuntime.value.memory_enabled
        analysisRuntime.value.max_debate_rounds = data.analysis.max_debate_rounds ?? analysisRuntime.value.max_debate_rounds
        analysisRuntime.value.max_risk_discuss_rounds = data.analysis.max_risk_discuss_rounds ?? analysisRuntime.value.max_risk_discuss_rounds
        analysisRuntime.value.online_tools = data.analysis.online_tools ?? analysisRuntime.value.online_tools
      }
    }
  } catch (error: any) {
    console.error('加载配置失败:', error)
    if (error.response?.status !== 404) {
      ElMessage.error(error.response?.data?.message || '加载配置失败')
    }
  } finally {
    loading.value = false
  }
}

// 保存配置
const handleSave = async () => {
  saving.value = true
  try {
    const data: Record<string, any> = {}
    paramsList.value.forEach(item => {
      data[item.key] = {
        temperature: item.temperature,
        max_tokens: item.max_tokens,
        timeout: item.timeout
      }
    })

    data.analysis = {
      ...data.analysis,
      memory_enabled: analysisRuntime.value.memory_enabled,
      max_debate_rounds: analysisRuntime.value.max_debate_rounds,
      max_risk_discuss_rounds: analysisRuntime.value.max_risk_discuss_rounds,
      online_tools: analysisRuntime.value.online_tools,
    }

    await axios.post('/api/config/analysis-params', data)

    ElMessage.success('保存成功')
  } catch (error: any) {
    console.error('保存失败:', error)
    ElMessage.error(error.response?.data?.message || '保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadConfig()
})
</script>

<style lang="scss" scoped>
.analysis-params-config {
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;

    h3 {
      margin: 0;
      font-size: 18px;
      font-weight: 600;
    }
  }

  .runtime-form {
    max-width: 520px;
  }
}
</style>
