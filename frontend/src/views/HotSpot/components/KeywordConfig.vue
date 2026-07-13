<template>
  <div class="keyword-config">
    <el-card shadow="never" v-loading="loading">
      <template #header>
        <div class="card-header">
          <span>舆情关键词配置</span>
          <el-button type="primary" @click="saveConfig" :loading="saving">
            保存配置
          </el-button>
        </div>
      </template>
      
      <div class="config-content">
        <!-- 分析模型 -->
        <div class="config-section">
          <h4>分析模型</h4>
          <p class="section-desc">选择用于舆情分析的大模型</p>
          <el-select
            v-model="config.model_key"
            placeholder="请选择模型"
            filterable
            clearable
            style="width: 100%;"
          >
            <el-option
              v-for="model in availableModels"
              :key="`${model.provider}::${model.model_name}`"
              :label="model.model_display_name || model.model_name"
              :value="`${model.provider}::${model.model_name}`"
            >
              <div style="display: flex; justify-content: space-between; align-items: center;">
                <span>{{ model.model_display_name || model.model_name }}</span>
                <el-tag size="small" type="info">{{ model.provider }}</el-tag>
              </div>
            </el-option>
          </el-select>
        </div>
        
        <!-- 监控关键词 -->
        <div class="config-section">
          <h4>监控关键词</h4>
          <p class="section-desc">配置要监控的关键词，系统将根据这些关键词筛选相关新闻</p>
          <div class="keyword-tags">
            <el-tag
              v-for="keyword in config.hot_keywords"
              :key="keyword"
              closable
              @close="removeKeyword(keyword)"
              size="large"
            >
              {{ keyword }}
            </el-tag>
            <el-input
              v-model="newKeyword"
              placeholder="输入关键词后按回车添加"
              @keyup.enter="addKeyword"
              size="small"
              style="width: 200px;"
            />
          </div>
        </div>
        
        <!-- 监控平台 -->
        <div class="config-section">
          <h4>监控平台</h4>
          <p class="section-desc">选择要监控的新闻平台</p>
          <el-checkbox-group v-model="config.enabled_platforms">
            <el-checkbox
              v-for="platform in availablePlatforms"
              :key="platform.id"
              :label="platform.id"
            >
              {{ platform.name }}
            </el-checkbox>
          </el-checkbox-group>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { ApiClient } from '@/api/request'
import { configApi } from '@/api/config'

// 状态
const loading = ref(false)
const saving = ref(false)
const availablePlatforms = ref<any[]>([])
const availableModels = ref<any[]>([])
// 配置对象（确保所有字段都有默认值）
const config = ref<any>({
  hot_keywords: [],
  enabled_platforms: [],
  model_key: ''
})
const newKeyword = ref('')

/**
 * 加载配置
 */
const loadConfig = async () => {
  loading.value = true
  try {
    // 🔥 修改：调用热点推送的配置接口
    try {
      const configResponse = await ApiClient.get('/api/hot-spot/config', {})
      console.log('📥 热点推送配置响应:', configResponse)
      
      if (configResponse && configResponse.success && configResponse.data) {
        const data = configResponse.data
        config.value = {
          hot_keywords: Array.isArray(data.hot_keywords) ? data.hot_keywords : [],
          enabled_platforms: Array.isArray(data.enabled_platforms) ? data.enabled_platforms : [],
          model_key: data.model_key || ''
        }
      }
    } catch (error) {
      console.error('❌ 加载配置失败:', error)
      // 使用默认配置
      config.value = {
        hot_keywords: [],
        enabled_platforms: [],
        model_key: ''
      }
    }
    
    // 🔥 修改：调用热点推送的平台列表接口
    try {
      const platformsResponse = await ApiClient.get('/api/hot-spot/platforms', {})
      console.log('📥 平台列表响应:', platformsResponse)
      
      if (platformsResponse && platformsResponse.success && platformsResponse.data) {
        availablePlatforms.value = Array.isArray(platformsResponse.data) ? platformsResponse.data : []
      } else {
        availablePlatforms.value = []
      }
    } catch (error) {
      console.error('❌ 加载平台列表失败:', error)
      availablePlatforms.value = []
    }
    
    // 加载可用模型列表
    try {
      const modelsResponse = await configApi.getLLMConfigs()
      console.log('📥 模型列表响应:', modelsResponse)
      
      if (Array.isArray(modelsResponse)) {
        availableModels.value = modelsResponse.filter((m: any) => m && m.enabled)
      }
    } catch (error) {
      console.error('❌ 加载模型列表失败:', error)
      availableModels.value = []
    }
  } catch (error: any) {
    console.error('❌ 加载配置失败:', error)
    ElMessage.error('加载配置失败')
  } finally {
    loading.value = false
  }
}

/**
 * 保存配置
 */
const saveConfig = async () => {
  saving.value = true
  try {
    // 🔥 修改：调用热点推送的配置保存接口
    const response = await ApiClient.post('/api/hot-spot/config', config.value)
    console.log('📤 保存配置响应:', response)
    
    if (response && response.success) {
      ElMessage.success('配置保存成功')
      // 重新加载配置，确保数据同步
      await loadConfig()
    }
  } catch (error: any) {
    console.error('❌ 保存配置失败:', error)
    const message = error.response?.data?.detail || error.message || '保存失败'
    ElMessage.error(message)
  } finally {
    saving.value = false
  }
}

/**
 * 添加关键词
 */
const addKeyword = () => {
  const keyword = newKeyword.value.trim()
  if (!keyword) return
  
  if (config.value.hot_keywords.includes(keyword)) {
    ElMessage.warning('关键词已存在')
    return
  }
  
  config.value.hot_keywords.push(keyword)
  newKeyword.value = ''
}

/**
 * 删除关键词
 */
const removeKeyword = (keyword: string) => {
  const index = config.value.hot_keywords.indexOf(keyword)
  if (index > -1) {
    config.value.hot_keywords.splice(index, 1)
  }
}

// 初始化
onMounted(() => {
  loadConfig()
})
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';
@import '@/styles/mixins/responsive';

.keyword-config {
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
    .config-section {
      margin-bottom: 32px;
      
      @include mobile {
        margin-bottom: 24px;
      }
      
      &:last-child {
        margin-bottom: 0;
      }
      
      h4 {
        margin: 0 0 8px 0;
        font-size: 16px;
        font-weight: 600;
        color: $clay-text-primary-light;
        
        html.dark & {
          color: $clay-text-primary-dark;
        }
        
        @include mobile {
          font-size: 15px;
        }
      }
      
      .section-desc {
        margin: 0 0 16px 0;
        font-size: 13px;
        color: $clay-text-secondary-light;
        line-height: 1.5;
        
        html.dark & {
          color: $clay-text-secondary-dark;
        }
        
        @include mobile {
          font-size: 12px;
          margin-bottom: 12px;
        }
      }
    }
    
    .keyword-tags {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      
      @include mobile {
        gap: 6px;
      }
      
      .el-tag {
        font-size: 14px;
        
        @include mobile {
          font-size: 13px;
        }
      }
      
      .el-input {
        @include mobile {
          width: 100% !important;
          margin-top: 8px;
        }
      }
    }
    
    .el-checkbox-group {
      display: flex;
      flex-direction: column;
      gap: 12px;
      
      @include mobile {
        gap: 10px;
      }
      
      .el-checkbox {
        margin-right: 0;
      }
    }
  }
}
</style>
