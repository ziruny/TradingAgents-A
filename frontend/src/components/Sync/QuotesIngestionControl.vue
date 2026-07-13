<template>
  <div class="quotes-ingestion-control">
    <el-card class="control-card" shadow="hover">
      <template #header>
        <div class="card-header">
          <el-icon class="header-icon"><TrendCharts /></el-icon>
          <span class="header-title">rt_k 实时日线主链</span>
        </div>
      </template>

      <div class="control-content">
        <TaState
          v-if="showState"
          :loading="stateLoading"
          :error="stateError"
          empty-text="暂无状态信息"
          :action-text="stateActionText"
          @action="refresh"
        />

        <template v-else>
          <div class="status-row">
            <div class="status-label">状态</div>
            <div class="status-value">
              <el-tag :type="statusTagType" size="large">
                {{ statusText }}
              </el-tag>
            </div>
          </div>

          <div class="status-row">
            <div class="status-label">最后同步</div>
            <div class="status-value">
              <span v-if="status?.sync_time">{{ status.sync_time }}</span>
              <span v-else>--</span>
            </div>
          </div>

          <div class="status-row">
            <div class="status-label">交易日</div>
            <div class="status-value">
              <span v-if="status?.trade_date">{{ status.trade_date }}</span>
              <span v-else>--</span>
            </div>
          </div>

          <div class="status-row">
            <div class="status-label">数据源</div>
            <div class="status-value">
              <span v-if="status?.data_source">{{ status.data_source }}</span>
              <span v-else>--</span>
            </div>
          </div>

          <div class="status-row">
            <div class="status-label">记录数</div>
            <div class="status-value">
              <span>{{ status?.success_count ?? 0 }} / {{ status?.total_count ?? 0 }}</span>
            </div>
          </div>

          <div class="status-row">
            <div class="status-label">成功率</div>
            <div class="status-value">
              <span v-if="status?.success_rate !== undefined">{{ formatSuccessRate(status.success_rate) }}</span>
              <span v-else>--</span>
            </div>
          </div>

          <el-alert
            v-if="status?.message"
            :title="status.message"
            :type="status?.status === 'failed' ? 'error' : 'info'"
            :closable="false"
            show-icon
            class="error-alert"
          />
        </template>

        <div v-if="!showState" class="action-buttons">
          <el-button
            size="default"
            :loading="refreshing"
            @click="refresh"
          >
            <el-icon><RefreshRight /></el-icon>
            刷新状态
          </el-button>

          <el-button
            type="primary"
            size="default"
            :loading="running"
            @click="showMode"
          >
            <el-icon><Refresh /></el-icon>
            查看运行模式
          </el-button>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, RefreshRight, TrendCharts } from '@element-plus/icons-vue'
import TaState from '@/components/Global/TaState.vue'
import {
  getDailyRtkSyncMode,
  getDailyRtkSyncStatus,
  type DailyRtkSyncStatus
} from '@/api/sync'

const status = ref<DailyRtkSyncStatus | null>(null)
const refreshing = ref(false)
const running = ref(false)
const initialLoading = ref(true)
const loadError = ref('')

const showState = computed(() => {
  if (stateLoading.value) return true
  if (Boolean(stateError.value)) return true
  return status.value === null
})

const stateLoading = computed(() => {
  return Boolean((initialLoading.value || refreshing.value) && status.value === null)
})

const stateError = computed(() => {
  return status.value === null ? loadError.value : ''
})

const stateActionText = computed(() => {
  if (stateLoading.value) return ''
  if (stateError.value) return '重试'
  return '刷新'
})

const statusText = computed(() => {
  if (!status.value) return '未知'
  if (status.value.status === 'completed') return '已完成'
  if (status.value.status === 'failed') return '失败'
  if (status.value.status === 'running') return '运行中'
  if (status.value.status === 'partial_success') return '部分成功'
  if (status.value.status === 'not_run') return '未运行'
  return status.value.status || '未知'
})

const statusTagType = computed(() => {
  if (!status.value) return 'info'
  if (status.value.status === 'completed') return 'success'
  if (status.value.status === 'failed') return 'danger'
  if (status.value.status === 'running') return 'warning'
  return 'info'
})

const formatSuccessRate = (value?: number) => {
  if (value === undefined || value === null) return '--'
  return `${(value * 100).toFixed(2)}%`
}

const refresh = async () => {
  try {
    refreshing.value = true
    loadError.value = ''
    const resp = await getDailyRtkSyncStatus()
    if (resp.success) {
      status.value = resp.data
    } else {
      const msg = resp.message || '获取状态失败'
      if (status.value === null) {
        loadError.value = msg
      }
      ElMessage.error(msg)
    }
  } catch (e: any) {
    const msg = e?.message || '获取状态失败'
    if (status.value === null) {
      loadError.value = msg
    }
    ElMessage.error(msg)
  } finally {
    refreshing.value = false
    if (initialLoading.value) {
      initialLoading.value = false
    }
  }
}

const showMode = async () => {
  try {
    running.value = true
    const resp = await getDailyRtkSyncMode()
    if (resp.success) {
      const mode = resp.data?.mode || 'scheduled_only'
      const cron = resp.data?.cron || '--'
      ElMessage.info(`当前模式: ${mode}，Cron: ${cron}`)
    } else {
      ElMessage.error(resp.message || '获取运行模式失败')
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '获取运行模式失败')
  } finally {
    running.value = false
  }
}

onMounted(async () => {
  await refresh()
})
</script>

<style scoped>
.control-card {
  width: 100%;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.header-icon {
  font-size: 18px;
  color: var(--el-color-primary);
}

.header-title {
  font-weight: 600;
}

.control-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.status-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.status-label {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}

.status-value {
  color: var(--el-text-color-primary);
  font-size: 13px;
}

.error-alert {
  margin-top: 4px;
}

.action-buttons {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 4px;
}
</style>
