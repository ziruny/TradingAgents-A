<template>
  <div class="ta-state" :class="{ 'is-centered': center }">
    <div v-if="loading" class="ta-state__loading">
      <el-skeleton :rows="rows" animated />
    </div>

    <div v-else-if="error" class="ta-state__result">
      <el-result icon="error" :title="errorTitle" :sub-title="error">
        <template #extra>
          <el-button v-if="actionText" type="primary" @click="emit('action')">
            {{ actionText }}
          </el-button>
        </template>
      </el-result>
    </div>

    <div v-else class="ta-state__result">
      <el-empty :description="emptyText">
        <el-button v-if="actionText" type="primary" @click="emit('action')">
          {{ actionText }}
        </el-button>
      </el-empty>
    </div>
  </div>
</template>

<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    loading?: boolean
    error?: string
    emptyText?: string
    errorTitle?: string
    actionText?: string
    center?: boolean
    rows?: number
  }>(),
  {
    loading: false,
    error: '',
    emptyText: '暂无数据',
    errorTitle: '加载失败',
    actionText: '',
    center: true,
    rows: 3
  }
)

const emit = defineEmits<{
  (e: 'action'): void
}>()

void props
</script>

<style scoped>
.ta-state {
  width: 100%;
}

.ta-state.is-centered {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 160px;
  padding: 12px 0;
}

.ta-state__loading {
  width: 100%;
}

.ta-state__result {
  width: 100%;
}
</style>
