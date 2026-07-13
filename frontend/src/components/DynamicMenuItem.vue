<template>
  <div class="dynamic-menu-item">
    <!-- 分组菜单 -->
    <template v-if="menu.type === 'group'">
      <el-sub-menu :index="menu.index">
        <template #title>
          <el-icon v-if="menu.icon">
            <component :is="getIconComponent(menu.icon)" />
          </el-icon>
          <span>{{ menu.title }}</span>
        </template>
        
        <!-- 递归渲染子菜单 -->
        <template v-if="menu.children && menu.children.length > 0">
          <DynamicMenuItem
            v-for="child in menu.children"
            :key="child._id"
            :menu="child"
          />
        </template>
      </el-sub-menu>
    </template>
    
    <!-- 单个菜单项 -->
    <template v-else>
      <el-menu-item 
        :index="menu.index"
        v-if="menuStore.hasPermission(menu.index)"
      >
        <el-icon v-if="menu.icon">
          <component :is="getIconComponent(menu.icon)" />
        </el-icon>
        <template #title>
          <span>{{ menu.title }}</span>
        </template>
      </el-menu-item>
    </template>
  </div>
</template>

<script setup lang="ts">
import { useMenuStore } from '@/stores/menu'
import type { RbacMenuDoc } from '@/api/rbac'

interface Props {
  menu: RbacMenuDoc
  icons?: Record<string, any> | ((name: string) => any)
}

const props = withDefaults(defineProps<Props>(), {
  icons: () => ({})
})

const menuStore = useMenuStore()

const getIconComponent = (iconName: string) => {
  if (!iconName) return null
  // Emoji characters — display as-is via null
  if (/^[\u{1F000}-\u{1FFFF}]/u.test(iconName)) return null
  if (typeof props.icons === 'function') return props.icons(iconName)
  return (props.icons as Record<string, any>)[iconName] || null
}

</script>

<style lang="scss" scoped>
.dynamic-menu-item {
  // 继承父级菜单样式
}
</style>
