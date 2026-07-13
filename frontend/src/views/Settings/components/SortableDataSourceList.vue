<template>
  <div class="sortable-datasource-list">
    <div class="list-header">
      <h4>{{ categoryDisplayName }}</h4>
      <div class="header-actions">
        <el-tag type="info" size="small">{{ dataSources.length }} 个数据源</el-tag>
        <el-button
          size="small"
          type="primary"
          icon="Sort"
          @click="$emit('manage-category', categoryId)"
        >
          管理分类
        </el-button>
      </div>
    </div>

    <div
      ref="sortableContainer"
      class="datasource-container"
      :class="{ 'drag-active': isDragging }"
    >
      <div
        v-for="(item, index) in dataSources"
        :key="item.name"
        class="datasource-item"
        :data-id="item.name"
      >
        <div class="drag-handle">
          <el-icon><Rank /></el-icon>
        </div>
        
        <div class="datasource-info">
          <div class="datasource-header">
            <span class="datasource-name">{{ item.display_name || item.name }}</span>
            <div class="datasource-tags">
              <el-tag
                :type="item.enabled ? 'success' : 'danger'"
                size="small"
              >
                {{ item.enabled ? '启用' : '禁用' }}
              </el-tag>
              <el-tag type="info" size="small">
                优先级: {{ item.priority }}
              </el-tag>
            </div>
          </div>
          
          <div class="datasource-details">
            <span class="datasource-type">{{ item.type }}</span>
            <span class="datasource-provider">{{ item.provider || '-' }}</span>
            <span class="datasource-desc">{{ item.description || '暂无描述' }}</span>
          </div>
        </div>

        <div class="datasource-actions">
          <el-input-number
            v-model="item.priority"
            :min="0"
            :max="100"
            size="small"
            controls-position="right"
            style="width: 100px"
            @change="updatePriority(item)"
          />
          <el-button
            size="small"
            @click="$emit('edit-datasource', item)"
          >
            编辑
          </el-button>
          <el-button
            size="small"
            type="info"
            :loading="testingDataSources[item.name]"
            @click="testDataSource(item)"
          >
            测试
          </el-button>
          <el-button
            size="small"
            @click="$emit('manage-grouping', item.name)"
          >
            分组
          </el-button>
          <el-button
            size="small"
            :type="item.enabled ? 'warning' : 'success'"
            @click="toggleDataSource(item)"
          >
            {{ item.enabled ? '禁用' : '启用' }}
          </el-button>
          <el-button
            size="small"
            type="danger"
            @click="$emit('delete-datasource', item)"
          >
            删除
          </el-button>
        </div>
      </div>

      <div v-if="dataSources.length === 0" class="empty-state">
        <el-empty description="该分类下暂无数据源" :image-size="60">
          <el-button
            type="primary"
            size="small"
            @click="$emit('add-datasource', categoryId)"
          >
            添加数据源
          </el-button>
        </el-empty>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Rank } from '@element-plus/icons-vue'
import Sortable from 'sortablejs'
import { configApi, type DataSourceConfig } from '@/api/config'

// Props
interface Props {
  categoryId: string
  categoryDisplayName: string
  dataSources: (DataSourceConfig & { priority: number; enabled: boolean })[]
}

const props = defineProps<Props>()

// Emits
const emit = defineEmits<{
  'update-order': [categoryId: string, orderedItems: Array<{name: string, priority: number}>]
  'edit-datasource': [dataSource: DataSourceConfig]
  'manage-grouping': [dataSourceName: string]
  'manage-category': [categoryId: string]
  'add-datasource': [categoryId: string]
  'delete-datasource': [dataSource: DataSourceConfig]
}>()

// Refs
const sortableContainer = ref<HTMLElement>()
const isDragging = ref(false)
const testingDataSources = ref<Record<string, boolean>>({})
let sortableInstance: Sortable | null = null

// 初始化拖拽排序
const initSortable = () => {
  if (!sortableContainer.value) return

  sortableInstance = Sortable.create(sortableContainer.value, {
    handle: '.drag-handle',
    animation: 150,
    ghostClass: 'sortable-ghost',
    chosenClass: 'sortable-chosen',
    dragClass: 'sortable-drag',
    
    onStart: () => {
      isDragging.value = true
    },
    
    onEnd: (evt) => {
      isDragging.value = false

      if (evt.oldIndex !== evt.newIndex && evt.oldIndex !== undefined && evt.newIndex !== undefined) {
        // 🔥 重要：根据拖动后的DOM顺序重新构建数据数组
        const container = sortableContainer.value
        if (!container) return

        // 获取拖动后的DOM元素顺序
        const items = Array.from(container.querySelectorAll('.datasource-item'))
        const orderedNames = items.map(item => (item as HTMLElement).dataset.id).filter(Boolean) as string[]

        // 根据新顺序构建优先级映射
        const orderedItems = orderedNames.map((name, index) => ({
          name,
          priority: orderedNames.length - index // 倒序，第一个优先级最高
        }))

        console.log('拖动排序完成:', orderedItems)

        // 发送更新事件
        emit('update-order', props.categoryId, orderedItems)
      }
    }
  })
}

// 销毁拖拽排序
const destroySortable = () => {
  if (sortableInstance) {
    sortableInstance.destroy()
    sortableInstance = null
  }
}

// 更新优先级
const updatePriority = async (item: DataSourceConfig & { priority: number; enabled: boolean }) => {
  try {
    await configApi.updateDataSourceGrouping(
      item.name,
      props.categoryId,
      { priority: item.priority }
    )
    
    ElMessage.success('优先级更新成功')
  } catch (error) {
    console.error('更新优先级失败:', error)
    ElMessage.error('更新优先级失败')
  }
}

// 切换数据源状态
const toggleDataSource = async (item: DataSourceConfig & { priority: number; enabled: boolean }) => {
  try {
    const newEnabled = !item.enabled
    
    // 如果是禁用操作，检查是否是该市场最后一个启用的数据源
    if (!newEnabled) {
      const enabledCount = props.dataSources.filter(ds => ds.enabled && ds.name !== item.name).length
      
      if (enabledCount === 0) {
        // 这是最后一个启用的数据源，显示警告
        await ElMessageBox.confirm(
          `警告：禁用 "${item.display_name || item.name}" 后，该市场分类将没有可用的数据源。这可能导致相关功能无法正常使用。确定要继续吗？`,
          '禁用确认',
          {
            confirmButtonText: '确定禁用',
            cancelButtonText: '取消',
            type: 'warning',
            dangerouslyUseHTMLString: false
          }
        )
      }
    }
    
    // 同时更新数据源配置和分组配置
    // 1. 更新分组配置
    await configApi.updateDataSourceGrouping(
      item.name,
      props.categoryId,
      { enabled: newEnabled }
    )
    
    // 2. 更新数据源配置本身
    await configApi.updateDataSourceConfig(item.name, {
      ...item,
      enabled: newEnabled
    })

    item.enabled = newEnabled
    ElMessage.success(`数据源已${newEnabled ? '启用' : '禁用'}`)
    
    // 如果禁用了最后一个数据源，显示额外提示
    if (!newEnabled && props.dataSources.filter(ds => ds.enabled).length === 0) {
      ElMessage.warning({
        message: '⚠️ 该市场分类已无可用数据源，相关功能可能无法正常使用',
        duration: 5000
      })
    }
  } catch (error: any) {
    // 用户取消操作
    if (error === 'cancel') {
      return
    }
    console.error('切换数据源状态失败:', error)
    ElMessage.error('切换数据源状态失败')
  }
}

// 测试数据源连接
const testDataSource = async (item: DataSourceConfig) => {
  try {
    testingDataSources.value[item.name] = true

    console.log('🧪 测试数据源:', item.name)

    const result = await configApi.testConfig({
      config_type: 'datasource',
      config_data: item
    })

    if (result.success) {
      ElMessage.success({
        message: `✅ ${result.message}`,
        duration: 3000
      })
    } else {
      ElMessage.error({
        message: `❌ ${result.message}`,
        duration: 5000
      })
    }
  } catch (error: any) {
    console.error('测试数据源失败:', error)
    ElMessage.error({
      message: `❌ 测试失败: ${error.message || '未知错误'}`,
      duration: 5000
    })
  } finally {
    testingDataSources.value[item.name] = false
  }
}

// 生命周期
onMounted(async () => {
  await nextTick()
  initSortable()
})

onUnmounted(() => {
  destroySortable()
})
</script>

<style lang="scss" scoped>
.sortable-datasource-list {
  margin-bottom: 24px;
  border: 1px solid var(--el-border-color);
  border-radius: 8px;
  overflow: hidden;

  .list-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 16px 20px;
    background: var(--el-fill-color-light);
    border-bottom: 1px solid var(--el-border-color);

    h4 {
      margin: 0;
      color: var(--el-text-color-primary);
      font-size: 16px;
    }

    .header-actions {
      display: flex;
      align-items: center;
      gap: 8px;
    }
  }

  .datasource-container {
    &.drag-active {
      background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
    }

    .datasource-item {
      display: flex;
      align-items: center;
      padding: 16px 20px;
      border-bottom: 1px solid var(--el-border-color-lighter);
      transition: all 0.3s ease;

      &:last-child {
        border-bottom: none;
      }

      &:hover {
        background: var(--el-fill-color-lighter);
      }

      .drag-handle {
        cursor: move;
        color: var(--el-text-color-placeholder);
        margin-right: 12px;
        padding: 4px;

        &:hover {
          color: var(--el-color-primary);
        }
      }

      .datasource-info {
        flex: 1;
        min-width: 0;

        .datasource-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 8px;

          .datasource-name {
            font-weight: 500;
            color: var(--el-text-color-primary);
            font-size: 14px;
          }

          .datasource-tags {
            display: flex;
            gap: 4px;
          }
        }

        .datasource-details {
          display: flex;
          gap: 16px;
          font-size: 12px;
          color: var(--el-text-color-regular);

          .datasource-type {
            font-weight: 500;
          }
        }
      }

      .datasource-actions {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-left: 16px;
      }
    }

    .empty-state {
      padding: 40px 20px;
      text-align: center;
    }
  }
}

// 拖拽样式
:global(.sortable-ghost) {
  opacity: 0.5;
  background: color-mix(in srgb, var(--el-color-primary) 14%, transparent);
}

:global(.sortable-chosen) {
  background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
}

:global(.sortable-drag) {
  background: var(--el-bg-color);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  transform: rotate(2deg);
}
</style>
