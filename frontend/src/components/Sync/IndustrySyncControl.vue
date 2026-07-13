<template>
  <el-card class="industry-sync-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <el-icon class="header-icon"><Grid /></el-icon>
        <span class="header-title">行业信息同步</span>
      </div>
    </template>

    <div class="control-content">
      <!-- 当前同步状态 -->
      <div class="sync-status-section">
        <h4 class="section-title">当前状态</h4>
        <div class="status-display">
          <el-tag 
            :type="getStatusType(syncStatus?.status)"
            size="large"
            class="status-tag"
          >
            {{ getStatusText(syncStatus?.status) }}
          </el-tag>
          <div v-if="syncStatus?.status === 'running'" class="progress-info">
            <el-progress 
              :percentage="getProgress()"
              :status="syncStatus.failed > 0 ? 'warning' : 'success'"
              :stroke-width="8"
            />
            <div class="progress-text">
              正在同步中... {{ syncStatus.total > 0 ? `${syncStatus.success}/${syncStatus.total}` : '' }}
            </div>
          </div>
        </div>
      </div>

      <!-- 同步统计 -->
      <div v-if="syncStatus && syncStatus.status !== 'never_run'" class="sync-stats-section">
        <h4 class="section-title">同步统计</h4>
        <div class="stats-grid">
          <div class="stat-item">
            <div class="stat-value">{{ syncStatus.total }}</div>
            <div class="stat-label">总数</div>
          </div>
          <div class="stat-item">
            <div class="stat-value success">{{ syncStatus.success }}</div>
            <div class="stat-label">成功</div>
          </div>
          <div class="stat-item">
            <div class="stat-value danger">{{ syncStatus.failed }}</div>
            <div class="stat-label">失败</div>
          </div>
          <div class="stat-item">
            <div class="stat-value info">{{ syncStatus.skipped || 0 }}</div>
            <div class="stat-label">跳过</div>
          </div>
        </div>

        <!-- 最后同步时间 -->
        <div v-if="syncStatus.finished_at" class="sync-time">
          <div class="time-label">完成时间:</div>
          <div class="time-value">{{ formatTime(syncStatus.finished_at) }}</div>
        </div>
      </div>

      <!-- 同步控制 -->
      <div class="sync-controls-section">
        <h4 class="section-title">同步操作</h4>
        
        <!-- 选项 -->
        <div class="sync-options">
          <el-form :model="syncForm" label-width="140px" size="default">
            <el-form-item label="跳过已有数据:">
              <el-switch
                v-model="syncForm.skip_existing"
                active-text="是"
                inactive-text="否"
              />
              <div class="form-help">
                跳过已有行业数据的股票，只同步缺失的
              </div>
            </el-form-item>
            
            <el-form-item label="强制同步:">
              <el-switch
                v-model="syncForm.force"
                active-text="是"
                inactive-text="否"
              />
              <div class="form-help">
                强制同步将忽略正在运行的同步任务
              </div>
            </el-form-item>
          </el-form>
        </div>

        <!-- 操作按钮 -->
        <div class="action-buttons">
          <el-button
            type="primary"
            size="large"
            :loading="syncing || syncStatus?.status === 'running'"
            :disabled="syncStatus?.status === 'running' && !syncForm.force"
            @click="startSync"
          >
            <el-icon><Refresh /></el-icon>
            {{ getSyncButtonText() }}
          </el-button>
          
          <el-button
            size="large"
            :loading="refreshing"
            @click="refreshStatus"
          >
            <el-icon><RefreshRight /></el-icon>
            刷新状态
          </el-button>
        </div>
      </div>

      <!-- 错误信息 -->
      <div v-if="syncStatus?.message && syncStatus.status === 'failed'" class="error-section">
        <el-alert
          :title="syncStatus.message"
          type="error"
          :closable="false"
          show-icon
        />
      </div>
    </div>
  </el-card>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Grid, Refresh, RefreshRight } from '@element-plus/icons-vue'
import axios from 'axios'

// 响应式数据
const syncing = ref(false)
const refreshing = ref(false)
const syncStatus = ref<any>(null)
const refreshTimer = ref<NodeJS.Timeout | null>(null)

// 表单数据
const syncForm = reactive({
  skip_existing: true,
  force: false
})

// 获取同步状态
const fetchSyncStatus = async () => {
  try {
    const response = await axios.get('/api/industry/sync/status')
    if (response.data.success) {
      syncStatus.value = response.data.data
    }
  } catch (err: any) {
    console.error('获取同步状态失败:', err)
  }
}

// 开始同步
const startSync = async () => {
  try {
    syncing.value = true
    
    const response = await axios.post('/api/industry/sync/trigger', null, {
      params: {
        force: syncForm.force,
        skip_existing: syncForm.skip_existing
      }
    })
    
    if (response.data.success) {
      ElMessage.success('行业信息同步任务已启动')
      // 开始轮询状态
      startStatusPolling()
    } else {
      ElMessage.error(`同步启动失败: ${response.data.message}`)
    }
  } catch (err: any) {
    console.error('启动同步失败:', err)
    ElMessage.error(`同步启动失败: ${err.message}`)
  } finally {
    syncing.value = false
  }
}

// 刷新状态
const refreshStatus = async () => {
  refreshing.value = true
  await fetchSyncStatus()
  refreshing.value = false
  ElMessage.success('状态已刷新')
}

// 开始状态轮询
const startStatusPolling = () => {
  if (refreshTimer.value) {
    clearInterval(refreshTimer.value)
  }

  let previousStatus = syncStatus.value?.status
  let pollCount = 0
  const maxPolls = 120 // 最多轮询120次（10分钟）

  refreshTimer.value = setInterval(async () => {
    pollCount++
    await fetchSyncStatus()

    const currentStatus = syncStatus.value?.status

    // 检查状态变化
    if (previousStatus === 'running' && currentStatus && currentStatus !== 'running') {
      showSyncCompletionNotification(currentStatus)
      stopStatusPolling()
      return
    }

    previousStatus = currentStatus

    // 如果同步完成，停止轮询
    if (currentStatus && !['running'].includes(currentStatus)) {
      stopStatusPolling()
      return
    }

    // 防止无限轮询
    if (pollCount >= maxPolls) {
      stopStatusPolling()
    }
  }, 5000) // 每5秒轮询一次
}

// 停止状态轮询
const stopStatusPolling = () => {
  if (refreshTimer.value) {
    clearInterval(refreshTimer.value)
    refreshTimer.value = null
  }
}

// 显示同步完成通知
const showSyncCompletionNotification = (status: string) => {
  const stats = syncStatus.value
  if (!stats) return

  const total = stats.total || 0
  const success = stats.success || 0
  const failed = stats.failed || 0
  const skipped = stats.skipped || 0

  let title = ''
  let message = ''
  let type: 'success' | 'warning' | 'error' = 'success'

  if (status === 'success') {
    title = '🎉 行业信息同步完成！'
    message = `处理了 ${total} 只股票，成功 ${success} 只，失败 ${failed} 只，跳过 ${skipped} 只`
    type = 'success'
  } else if (status === 'failed') {
    title = '❌ 行业信息同步失败！'
    message = stats.message || '未知错误'
    type = 'error'
  }

  ElMessage({
    message: `${title} ${message}`,
    type,
    duration: 8000,
    showClose: true
  })
}

// 获取状态类型
const getStatusType = (status?: string) => {
  const typeMap: Record<string, string> = {
    idle: 'info',
    running: 'warning',
    success: 'success',
    failed: 'danger',
    never_run: 'info'
  }
  return typeMap[status || 'never_run'] || 'info'
}

// 获取状态文本
const getStatusText = (status?: string) => {
  const textMap: Record<string, string> = {
    idle: '空闲',
    running: '运行中',
    success: '成功',
    failed: '失败',
    never_run: '未运行'
  }
  return textMap[status || 'never_run'] || '未知'
}

// 获取进度百分比
const getProgress = () => {
  if (!syncStatus.value || syncStatus.value.total === 0) return 0
  return Math.round((syncStatus.value.success / syncStatus.value.total) * 100)
}

// 获取同步按钮文本
const getSyncButtonText = () => {
  if (syncing.value) return '启动中...'

  const status = syncStatus.value?.status
  if (status === 'running') {
    const progress = getProgress()
    if (progress > 0) {
      return `同步中 ${progress}%`
    }
    return '同步中...'
  }

  return '开始同步'
}

// 格式化时间
const formatTime = (isoString: string) => {
  try {
    const date = new Date(isoString)
    return date.toLocaleString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    })
  } catch {
    return isoString
  }
}

// 组件挂载
onMounted(async () => {
  await fetchSyncStatus()
  
  // 如果正在同步，开始轮询
  if (syncStatus.value?.status === 'running') {
    startStatusPolling()
  }
})

// 组件卸载
onUnmounted(() => {
  stopStatusPolling()
})
</script>

<style scoped lang="scss">
.industry-sync-card {
  .card-header {
    display: flex;
    align-items: center;
    
    .header-icon {
      margin-right: 8px;
      color: var(--el-color-primary);
    }
    
    .header-title {
      font-weight: 600;
    }
  }
}

.control-content {
  .section-title {
    margin: 0 0 16px 0;
    font-size: 16px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .sync-status-section {
    margin-bottom: 24px;
    
    .status-display {
      .status-tag {
        margin-bottom: 12px;
      }
      
      .progress-info {
        .progress-text {
          margin-top: 8px;
          font-size: 14px;
          color: var(--el-text-color-regular);
        }
      }
    }
  }

  .sync-stats-section {
    margin-bottom: 24px;
    
    .stats-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 16px;
      margin-bottom: 16px;
      
      .stat-item {
        text-align: center;
        padding: 16px;
        border: 1px solid var(--el-border-color-light);
        border-radius: 8px;
        
        .stat-value {
          font-size: 24px;
          font-weight: 600;
          margin-bottom: 4px;
          
          &.success { color: var(--el-color-success); }
          &.danger { color: var(--el-color-danger); }
          &.info { color: var(--el-color-info); }
        }
        
        .stat-label {
          font-size: 14px;
          color: var(--el-text-color-secondary);
        }
      }
    }

    .sync-time {
      display: flex;
      align-items: center;
      gap: 8px;

      .time-label {
        font-size: 14px;
        color: var(--el-text-color-regular);
      }

      .time-value {
        font-size: 14px;
        color: var(--el-text-color-primary);
        font-weight: 500;
      }
    }
  }

  .sync-controls-section {
    margin-bottom: 24px;
    
    .sync-options {
      margin-bottom: 20px;
      
      .form-help {
        font-size: 12px;
        color: var(--el-text-color-secondary);
        margin-top: 4px;
      }
    }
    
    .action-buttons {
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
    }
  }

  .error-section {
    margin-top: 16px;
  }
}

@media (max-width: 768px) {
  .control-content {
    .sync-stats-section {
      .stats-grid {
        grid-template-columns: repeat(2, 1fr);
      }
    }
    
    .sync-controls-section {
      .action-buttons {
        flex-direction: column;
        
        .el-button {
          width: 100%;
        }
      }
    }
  }
}
</style>
