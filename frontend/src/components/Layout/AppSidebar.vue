<template>
  <aside
    :class="[
      'app-sidebar',
      {
        'app-sidebar--collapsed': collapsed
      }
    ]"
  >
    <!-- 折叠按钮 -->
    <button class="app-sidebar__toggle" @click="toggleCollapse">
      <el-icon>
        <Expand v-if="collapsed" />
        <Fold v-else />
      </el-icon>
    </button>

    <!-- 导航菜单 -->
    <el-menu
      :default-active="currentRoute"
      :collapse="collapsed"
      :router="true"
      class="app-sidebar__menu"
    >
      <SidebarMenuNode
        v-for="item in menuStore.menuTree"
        :key="item.index"
        :node="item"
        :icons="iconResolver"
      />
    </el-menu>

    <!-- 底部信息 -->
    <div v-if="!collapsed" class="app-sidebar__footer">
      <div class="app-sidebar__version">v{{ version }}</div>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import {
  Expand,
  Fold,
} from '@element-plus/icons-vue'
import { useMenuStore } from '@/stores/menu'
import SidebarMenuNode from './SidebarMenuNode.vue'
import { resolveIcon } from '@/utils/iconResolver'

const route = useRoute()
const menuStore = useMenuStore()

const iconResolver = (name: string) => resolveIcon(name)

const version = '1.0.0'
const collapsed = ref(false)

const currentRoute = computed(() => route.path)

const emit = defineEmits<{
  collapse: [collapsed: boolean]
}>()

const toggleCollapse = () => {
  collapsed.value = !collapsed.value
  emit('collapse', collapsed.value)
  localStorage.setItem('sidebar-collapsed', String(collapsed.value))
}

const restoreState = () => {
  const saved = localStorage.getItem('sidebar-collapsed')
  if (saved !== null) {
    collapsed.value = saved === 'true'
  }
}

restoreState()

onMounted(() => {
  if (menuStore.menuTree.length === 0) {
    menuStore.fetchUserMenus()
  }
})
</script>

<style scoped lang="scss">
@import '@/styles/variables/index.scss';
@import '@/styles/mixins/responsive';

.app-sidebar {
  position: fixed;
  top: 64px;
  left: 0;
  bottom: 0;
  width: 240px;
  background: var(--bg-sidebar);
  border-right: 1px solid var(--border-color);
  transition: width $duration-base $ease-in-out;
  z-index: 900;
  display: flex;
  flex-direction: column;

  @include mobile {
    display: none;
  }

  @include tablet {
    display: none;
  }

  &__toggle {
    position: absolute;
    top: $spacing-4;
    right: -12px;
    width: 24px;
    height: 24px;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 0;
    border: 1px solid var(--border-color);
    border-radius: $radius-full;
    background: var(--bg-primary);
    color: var(--text-secondary);
    cursor: pointer;
    transition: all $duration-fast $ease-in-out;
    z-index: 1;

    &:hover {
      color: var(--text-primary);
      background: var(--bg-secondary);
      transform: scale(1.1);
    }
  }

  &__menu {
    flex: 1;
    overflow-y: auto;
    border-right: none;
  }

  &__footer {
    padding: $spacing-4;
    border-top: 1px solid var(--border-color);
  }

  &__version {
    font-size: $font-size-sm;
    color: var(--text-tertiary);
    text-align: center;
  }

  &--collapsed {
    width: 64px;

    &__footer {
      display: none;
    }
  }
}
</style>
