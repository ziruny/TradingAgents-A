<template>
  <el-menu
    :default-active="activeMenu"
    :collapse="appStore.sidebarCollapsed"
    :unique-opened="true"
    router
    class="sidebar-menu"
  >
    <SidebarMenuNode v-for="n in menu" :key="n.index" :node="n" :icons="iconResolver" />
  </el-menu>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAppStore } from '@/stores/app'
import { useMenuStore } from '@/stores/menu'
import SidebarMenuNode from './SidebarMenuNode.vue'
import { resolveIcon } from '@/utils/iconResolver'

const route = useRoute()
const appStore = useAppStore()
const menuStore = useMenuStore()

const iconResolver = (name: string) => resolveIcon(name)

// 使用动态菜单
const menu = computed(() => menuStore.menuTree)

const activeMenu = computed(() => route.fullPath)
</script>

<style lang="scss" scoped>
@import '@/styles/mixins/claymorphism';
@import '@/styles/variables/claymorphism';

.sidebar-menu {
  border: none;
  height: 100%;
  background: transparent;

  --sidebar-menu-item-height: 48px;
  --sidebar-menu-item-padding-x: 14px;

  :deep(.el-menu-item),
  :deep(.el-sub-menu__title) {
    @include clay-base($clay-radius-base);
    
    height: var(--sidebar-menu-item-height);
    line-height: var(--sidebar-menu-item-height);
    margin: 3px 8px;
    color: $clay-text-secondary-light;
    background: rgba(0, 0, 0, 0.02);
    border: none;
    
    html.dark & {
      color: $clay-text-secondary-dark;
      background: rgba(255, 255, 255, 0.03);
    }
    
    // 图标粘土拟态样式
    .el-icon {
      @include clay-raised('sm', 8px);
      width: 38px;
      height: 38px;
      font-size: 19px;
      display: flex;
      align-items: center;
      justify-content: center;
      margin-right: 12px;
      background: rgba(0, 0, 0, 0.03);
      
      html.dark & {
        background: rgba(255, 255, 255, 0.05);
      }
    }
  }

  :deep(.el-menu-item:hover),
  :deep(.el-sub-menu__title:hover) {
    @include clay-raised('sm', $clay-radius-base);
    color: $clay-text-primary-light;
    background: rgba(0, 0, 0, 0.05);
    
    html.dark & {
      color: $clay-text-primary-dark;
      background: rgba(255, 255, 255, 0.08);
    }
    
    .el-icon {
      background: rgba(74, 158, 255, 0.1);
      color: $clay-primary;
      transform: translateY(-1px);
      
      html.dark & {
        background: rgba(74, 158, 255, 0.15);
      }
    }
  }

  :deep(.el-menu-item.is-active) {
    @include clay-inset('sm', $clay-radius-base);
    color: $clay-primary;
    background: rgba(74, 158, 255, 0.1);
    font-weight: 600;
    
    html.dark & {
      background: rgba(74, 158, 255, 0.15);
    }
    
    .el-icon {
      color: white;
      background: $gradient-primary;
      box-shadow: 0 4px 8px rgba(74, 158, 255, 0.3);
      
      html.dark & {
        box-shadow: 0 4px 8px rgba(74, 158, 255, 0.4);
      }
    }
  }

  :deep(.el-sub-menu.is-active > .el-sub-menu__title),
  :deep(.el-sub-menu.is-opened > .el-sub-menu__title) {
    color: $clay-primary;
    font-weight: 600;
    
    .el-icon {
      color: $clay-primary;
      background: rgba(74, 158, 255, 0.1);
      
      html.dark & {
        color: $dark-text-primary;
        background: linear-gradient(135deg, rgba(74, 158, 255, 0.28), rgba(42, 90, 142, 0.42));
        box-shadow: 0 4px 12px rgba(74, 158, 255, 0.22);
      }
    }
  }

  :deep(.el-menu),
  :deep(.el-menu--inline),
  :deep(.el-menu--popup) {
    background-color: transparent !important;
  }
  
  // 子菜单箭头
  :deep(.el-sub-menu__icon-arrow) {
    position: static !important;
    margin-left: 6px !important;
    margin-right: 0 !important;
    margin-top: 0 !important;
    color: inherit;
    transition: $clay-transition-fast;
    font-size: 10px;
    opacity: 0.6;
    box-shadow: none !important;
  }
  
  // 悬停时箭头变深
  :deep(.el-sub-menu__title:hover .el-sub-menu__icon-arrow) {
    opacity: 0.8;
  }
  
  // 激活状态箭头更明显
  :deep(.el-sub-menu.is-active > .el-sub-menu__title .el-sub-menu__icon-arrow),
  :deep(.el-sub-menu.is-opened > .el-sub-menu__title .el-sub-menu__icon-arrow) {
    opacity: 1;
  }
  
  // 折叠状态：右箭头
  :deep(.el-sub-menu__title .el-sub-menu__icon-arrow) {
    transform: rotate(-90deg);
  }
  
  // 展开状态：下箭头
  :deep(.el-sub-menu.is-opened > .el-sub-menu__title .el-sub-menu__icon-arrow) {
    transform: rotate(0deg);
  }
  
  :deep(.el-menu--inline) {
    background: transparent;
    
    .el-menu-item {
      // 子菜单项左边距 = 父菜单左边距(8px) + 父菜单内边距(14px) + 图标宽度(38px) + 图标右边距(12px) + 额外缩进(8px)
      // 使用固定值和 !important 确保在生产环境中正确应用
      padding-left: 80px !important; // = 8px + 14px + 38px + 12px + 8px
      margin-left: 0 !important;
      margin-right: 0 !important;
      
      &::before {
        content: '';
        position: absolute;
        left: 64px; // = 8px + 14px + 38px + 12px - 8px
        top: 50%;
        transform: translateY(-50%);
        width: 4px;
        height: 4px;
        border-radius: 50%;
        background: $clay-text-tertiary-light;
        transition: $clay-transition-fast;
        
        html.dark & {
          background: $clay-text-tertiary-dark;
        }
      }
      
      &:hover::before,
      &.is-active::before {
        background: $clay-primary;
        transform: translateY(-50%) scale(1.5);
      }
    }
  }
  
  // 折叠状态
  &.el-menu--collapse {
    :deep(.el-menu-item),
    :deep(.el-sub-menu__title) {
      margin-left: 0 !important;
      margin-right: 0 !important;
    }
    
    :deep(.el-sub-menu__title .el-sub-menu__icon-arrow) {
      display: none !important;
    }
  }
}
</style>

<!-- 🔥 非 scoped 样式，强制覆盖 Element Plus -->
<style lang="scss">
// 强制子菜单缩进 - 全局样式，最高优先级
.sidebar-menu .el-menu--inline .el-menu-item {
  padding-left: 80px !important;
}

// 强制所有层级的内联子菜单背景透明，避免深色背景叠加
.sidebar-menu .el-menu--inline,
.sidebar-menu .el-menu--inline .el-menu--inline,
.sidebar-menu .el-sub-menu .el-menu,
.sidebar-menu .el-sub-menu .el-sub-menu .el-menu,
.sidebar-menu .el-sub-menu__list {
  background-color: transparent !important;
  background: transparent !important;
}

// 覆盖 Element Plus 暗色主题下对嵌套子菜单的背景色
html.dark .sidebar-menu .el-menu--inline,
html.dark .sidebar-menu .el-sub-menu .el-menu,
html.dark .sidebar-menu .el-sub-menu__list {
  background-color: transparent !important;
  background: transparent !important;
}
</style>
