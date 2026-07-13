<template>
  <el-menu-item v-if="node.type === 'item'" :index="node.index">
    <el-icon v-if="IconComp && node.icon"><component :is="IconComp" /></el-icon>
    <template #title>{{ node.title }}</template>
  </el-menu-item>

  <el-sub-menu v-else-if="groupVisible" :index="node.index">
    <template #title>
      <el-icon v-if="IconComp && node.icon"><component :is="IconComp" /></el-icon>
      <span>{{ node.title }}</span>
    </template>

    <SidebarMenuNode
      v-for="child in visibleChildren"
      :key="child.index"
      :node="child"
      :icons="icons"
      :inherited-required-permissions="combinedRequiredPermissions"
      :inherited-admin-only="combinedAdminOnly"
    />
  </el-sub-menu>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useAuthStore } from '@/stores/auth'
import type { SidebarMenuNode } from '@/constants/sidebarMenu'

const props = defineProps<{
  node: SidebarMenuNode
  icons: Record<string, any> | ((name: string) => any)
  inheritedRequiredPermissions?: string[]
  inheritedAdminOnly?: boolean
}>()

const authStore = useAuthStore()

const combinedRequiredPermissions = computed(() => {
  const parentReq = props.inheritedRequiredPermissions || []
  const selfReq = props.node.requiredPermissions || []
  return [...parentReq, ...selfReq]
})

const combinedAdminOnly = computed(() => {
  return Boolean(props.inheritedAdminOnly || props.node.adminOnly)
})

const canAccess = (n: SidebarMenuNode, inheritedReq: string[] = [], inheritedAdminOnly = false): boolean => {
  if (inheritedAdminOnly || n.adminOnly) return authStore.isAdmin
  const req = [...inheritedReq, ...(n.requiredPermissions || [])]
  if (req.length === 0) return true

  // Compatibility: if user has no RBAC permissions assigned yet, do not block app.* routes/menus.
  // admin.* remains strict (otherwise non-admin could access admin pages).
  if (authStore.permissions.length === 0) {
    const allApp = req.every(p => String(p).startsWith('app.'))
    if (allApp) return true
  }
  return req.every(p => authStore.hasPermission(p))
}

const visibleChildren = computed(() => {
  const children = props.node.children || []
  return children.filter(c => {
    if (c.type === 'group') {
      const nextInheritedReq = [...combinedRequiredPermissions.value, ...(c.requiredPermissions || [])]
      const nextInheritedAdminOnly = Boolean(combinedAdminOnly.value || c.adminOnly)
      const anyChildVisible = (c.children || []).some(gc => canAccess(gc, nextInheritedReq, nextInheritedAdminOnly))
      return anyChildVisible
    }
    return canAccess(c, combinedRequiredPermissions.value, combinedAdminOnly.value)
  })
})

const groupVisible = computed(() => {
  if (props.node.type !== 'group') return true
  const canSeeGroup = canAccess(props.node, props.inheritedRequiredPermissions || [], Boolean(props.inheritedAdminOnly))
  return canSeeGroup && visibleChildren.value.length > 0
})

const IconComp = computed(() => {
  const key = props.node.icon
  if (!key) return null
  if (typeof props.icons === 'function') return props.icons(key)
  return (props.icons as Record<string, any>)[key] || null
})
</script>
