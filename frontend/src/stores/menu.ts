import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { rbacApi, type RbacMenuDoc } from '@/api/rbac'
import { useAuthStore } from './auth'
import type { SidebarMenuNode } from '@/constants/sidebarMenu'

interface MenuState {
  menus: RbacMenuDoc[]
  flatMenus: RbacMenuDoc[]
  loading: boolean
  error: string | null
}

export const useMenuStore = defineStore('menu', () => {
  // 状态
  const state = ref<MenuState>({
    menus: [],
    flatMenus: [],
    loading: false,
    error: null
  })

  // 计算属性
  const menuTree = computed(() => {
    const tree = buildMenuTree(state.value.flatMenus)
    return tree.map(convertToSidebarMenuNode) // 转换为SidebarMenuNode类型
  })

  const menuMap = computed(() => {
    const map = new Map<string, RbacMenuDoc>()
    state.value.flatMenus.forEach(menu => {
      map.set(menu.index, menu)
    })
    return map
  })

  // 方法
  const fetchUserMenus = async () => {
    const authStore = useAuthStore()
    if (!authStore.isAuthenticated) {
      state.value.menus = []
      state.value.flatMenus = []
      return
    }

    state.value.loading = true
    state.value.error = null

    try {
      const response = await rbacApi.getMyMenus()
      state.value.menus = response.data.menus
      state.value.flatMenus = response.data.flat
    } catch (error) {
      console.error('Failed to fetch user menus:', error)
      state.value.error = '获取菜单失败'
      state.value.menus = []
      state.value.flatMenus = []
    } finally {
      state.value.loading = false
    }
  }

  // 转换RbacMenuDoc为SidebarMenuNode的适配器函数
  const convertToSidebarMenuNode = (menu: RbacMenuDoc): SidebarMenuNode => {
    return {
      type: menu.type as 'item' | 'group', // 类型断言
      title: menu.title,
      index: menu.index,
      icon: menu.icon || undefined,
      requiredPermissions: menu.permissions,
      adminOnly: false,
      children: menu.children?.map(convertToSidebarMenuNode) || []
    }
  }

  const sortMenus = (items: RbacMenuDoc[]): RbacMenuDoc[] => {
    return items.sort((a, b) => {
      const orderDiff = (a.sort_order ?? 0) - (b.sort_order ?? 0)
      if (orderDiff !== 0) return orderDiff
      return (a.title || '').localeCompare(b.title || '', 'zh-Hans-CN')
    })
  }

  const buildMenuTree = (menus: RbacMenuDoc[]): RbacMenuDoc[] => {
    const menuMap = new Map<string, RbacMenuDoc>()
    const rootMenus: RbacMenuDoc[] = []
    const getMenuId = (menu: RbacMenuDoc) => String(menu._id || menu.id || '').trim()

    // 创建菜单映射
    menus.forEach(menu => {
      const menuId = getMenuId(menu)
      if (menuId) {
        menuMap.set(menuId, { ...menu, _id: menuId, children: [] })
      }
    })

    // 构建树形结构
    menus.forEach(menu => {
      const menuId = getMenuId(menu)
      if (!menuId) return
      
      const menuNode = menuMap.get(menuId)
      if (!menuNode) return
      
      if (menu.parent_id && menuMap.has(menu.parent_id)) {
        const parent = menuMap.get(menu.parent_id)
        if (parent && !parent.children) {
          parent.children = []
        }
        if (parent) {
          parent.children!.push(menuNode)
        }
      } else {
        rootMenus.push(menuNode)
      }
    })

    for (const menu of menuMap.values()) {
      if (menu.children?.length) {
        sortMenus(menu.children)
      }
    }

    return sortMenus(rootMenus)
  }

  const getMenuByIndex = (index: string): RbacMenuDoc | undefined => {
    return menuMap.value.get(index)
  }

  const hasPermission = (index: string): boolean => {
    const menu = getMenuByIndex(index)
    if (!menu) return false
    
    const authStore = useAuthStore()
    if (authStore.user?.is_admin) return true
    
    // 检查用户是否有菜单要求的权限
    return menu.permissions.every(perm => authStore.permissions?.includes(perm))
  }

  const clearMenus = () => {
    state.value.menus = []
    state.value.flatMenus = []
    state.value.error = null
  }

  // 初始化
  const init = async () => {
    await fetchUserMenus()
  }

  return {
    // 状态
    menus: computed(() => state.value.menus),
    flatMenus: computed(() => state.value.flatMenus),
    loading: computed(() => state.value.loading),
    error: computed(() => state.value.error),
    menuTree,
    menuMap,
    
    // 方法
    fetchUserMenus,
    getMenuByIndex,
    hasPermission,
    clearMenus,
    init
  }
})

// 导出类型
export type MenuStore = ReturnType<typeof useMenuStore>
