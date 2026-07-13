<template>
  <div class="dynamic-menu">
    <template v-if="menuStore.loading">
      <div class="menu-loading">
        <el-skeleton :rows="3" animated />
      </div>
    </template>
    
    <template v-else-if="menuStore.error">
      <div class="menu-error">
        <el-empty description="菜单加载失败" />
      </div>
    </template>
    
    <template v-else>
      <template v-for="menu in menuStore.menuTree" :key="menu._id">
        <DynamicMenuItem :menu="menu" :icons="iconResolver" />
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
import { onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useMenuStore } from '@/stores/menu'
import DynamicMenuItem from './DynamicMenuItem.vue'
import { resolveIcon } from '@/utils/iconResolver'

const iconResolver = (name: string) => resolveIcon(name)

const route = useRoute()
const menuStore = useMenuStore()

// 监听路由变化，可能需要重新加载菜单
watch(() => route.path, () => {
  // 可以在这里添加路由变化的处理逻辑
}, { immediate: true })

// 组件挂载时初始化菜单
onMounted(async () => {
  await menuStore.init()
})
</script>

<style lang="scss" scoped>
.dynamic-menu {
  .menu-loading,
  .menu-error {
    padding: 16px;
  }
}
</style>
