<template>
  <div class="rbac-management">
    <div class="header">
      <div class="title">RBAC 管理</div>
      <div class="actions">
        <el-button type="primary" :loading="bootstrapLoading" @click="onBootstrap">一键初始化默认权限/角色</el-button>
        <el-button :loading="reloadLoading" @click="reloadAll">刷新</el-button>
      </div>
    </div>

    <el-row :gutter="12">
      <el-col :span="12">
        <el-card>
          <template #header>
            <div class="card-header">
              <div class="card-title">权限</div>
              <div class="card-help-text">
                权限树唯一来源为菜单主数据；当前已加载 {{ menuItems.length }} 条，展示 {{ displayedMenuData.length }} 条
              </div>
            </div>
          </template>
          <el-alert
            v-if="menuLoadError"
            :title="menuLoadError"
            type="error"
            :closable="false"
            show-icon
            class="menu-load-alert"
          />
          <div class="permission-panel" v-loading="reloadLoading">
            <el-empty
              v-if="displayedMenuData.length === 0"
              description="暂无菜单权限数据"
              :image-size="72"
            />
            <el-tree
              v-else
              :data="displayedMenuData"
              node-key="code"
              :props="{ children: 'children', label: 'name' }"
              default-expand-all
              class="permission-display-tree"
            >
              <template #default="{ data }">
                <div class="permission-display-node">
                  <div class="permission-display-main">
                    <el-icon v-if="data.icon" class="menu-icon"><component :is="data.icon" /></el-icon>
                    <span class="permission-display-name">{{ data.name }}</span>
                  </div>
                  <span v-if="data.effectivePermissions && data.effectivePermissions.length > 0" class="perm-code">
                    {{ data.effectivePermissions.join(', ') }}
                  </span>
                </div>
              </template>
            </el-tree>
          </div>
        </el-card>
      </el-col>

      <el-col :span="12">
        <el-card>
          <template #header>
            <div class="card-header">
              <div class="card-title">角色</div>
              <div class="card-actions">
                <el-button size="small" @click="openCreateRole">新增</el-button>
                <el-button size="small" :disabled="!selectedRole" @click="openEditRole">编辑</el-button>
              </div>
            </div>
          </template>
          <el-table :data="roles" size="small" height="420" v-loading="reloadLoading" @row-click="onRoleRowClick">
            <el-table-column prop="code" label="code" min-width="160" />
            <el-table-column prop="name" label="名称" min-width="140" />
            <el-table-column prop="description" label="描述" min-width="200" />
          </el-table>

          <div v-if="selectedRole" class="role-detail">
            <div class="role-detail-title">已选角色：{{ selectedRole.code }}（{{ selectedRole.name }}）</div>
            <el-tag v-for="p in selectedRole.permission_codes" :key="p" size="small" class="perm-tag">{{ p }}</el-tag>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-card class="assign-card">
      <template #header>
        <div class="card-title">给用户分配角色</div>
      </template>

      <el-form :model="assignForm" label-width="90px" @submit.prevent>
        <el-form-item label="用户">
          <el-select
            v-model="assignForm.user_id"
            filterable
            remote
            clearable
            reserve-keyword
            :remote-method="onUserSearch"
            :loading="userSearchLoading"
            placeholder="搜索用户名/邮箱"
            @change="onAssignUserChange"
          >
            <el-option
              v-for="u in userOptions"
              :key="String((u as any).id || (u as any)._id || '')"
              :label="formatUserLabel(u as any)"
              :value="String((u as any).id || (u as any)._id || '')"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="assignForm.role_codes" multiple filterable placeholder="选择角色">
            <el-option v-for="r in roles" :key="r.code" :label="`${r.name} (${r.code})`" :value="r.code" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="assignLoading" @click="onAssignRoles">保存</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-dialog v-model="roleDialogVisible" :title="roleDialogTitle" width="680px">
      <el-form :model="roleForm" label-width="90px" @submit.prevent>
        <el-form-item label="code">
          <el-input v-model="roleForm.code" :disabled="roleFormMode === 'edit'" placeholder="如：ops_admin" />
        </el-form-item>
        <el-form-item label="名称">
          <el-input v-model="roleForm.name" placeholder="角色名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="roleForm.description" placeholder="可选" />
        </el-form-item>
        <el-form-item label="权限">
          <div class="perm-catalog">
            <div class="perm-catalog-toolbar">
              <el-input v-model="permissionSearch" clearable placeholder="搜索菜单" />
            </div>

            <el-tree
              ref="permissionTreeRef"
              :data="filteredMenuTreeData"
              :props="{ children: 'children', label: 'name' }"
              :default-checked-keys="getDefaultCheckedKeys()"
              :default-expanded-keys="[]"
              show-checkbox
              node-key="code"
              @check="onTreeCheck"
              class="permission-tree"
            >
              <template #default="{ node, data }">
                <span class="tree-node">
                  <el-icon v-if="data.icon" class="tree-icon"><component :is="data.icon" /></el-icon>
                  <span class="tree-label">{{ data.name }}</span>
                  <span v-if="data.effectivePermissions.length > 0" class="tree-perm">({{ data.effectivePermissions.join(', ') }})</span>
                </span>
              </template>
            </el-tree>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="roleDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="roleSaveLoading" @click="onSaveRole">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { rbacApi } from '@/api/rbac'
import { useAuthStore } from '@/stores/auth'
import { type RbacPermissionDoc, type RbacRoleDoc, type RbacMenuDoc } from '@/api/rbac'
import { authApi } from '@/api/auth'
import { resolveIcon } from '@/utils/iconResolver'

const reloadLoading = ref(false)
const bootstrapLoading = ref(false)
const assignLoading = ref(false)

const permissions = ref<RbacPermissionDoc[]>([])
const roles = ref<RbacRoleDoc[]>([])
const selectedRole = ref<RbacRoleDoc | null>(null)
const menuItems = ref<RbacMenuDoc[]>([])
const menuLoadError = ref('')

const assignForm = ref<{ user_id: string; role_codes: string[] }>({
  user_id: '',
  role_codes: []
})

const userSearchLoading = ref(false)
const userOptions = ref<any[]>([])

const roleDialogVisible = ref(false)
const roleSaveLoading = ref(false)
const roleFormMode = ref<'create' | 'edit'>('create')
const roleForm = ref<{ code: string; name: string; description: string | null; permission_codes: string[] }>({
  code: '',
  name: '',
  description: null,
  permission_codes: []
})

const permissionSearch = ref('')
const customPermCode = ref('')
const permCollapseActive = ref<string[]>(['app', 'admin'])

type CatalogItem = { code: string; label: string }
type CatalogGroup = { key: string; title: string; items: CatalogItem[] }
type MenuPermissionNode = {
  code: string
  name: string
  description: string
  icon?: any
  permissions: string[]
  effectivePermissions: string[]
  children?: MenuPermissionNode[]
}

const permissionCatalog = computed<CatalogGroup[]>(() => {
  const groups: CatalogGroup[] = []

  // 从数据库中的权限动态生成分组
  const dbPermissions = permissions.value || []
  
  // 按功能模块分组
  const settingsItems: CatalogItem[] = []
  const analysisItems: CatalogItem[] = []
  const systemItems: CatalogItem[] = []
  const coreItems: CatalogItem[] = []
  const otherItems: CatalogItem[] = []
  
  for (const p of dbPermissions) {
    const code = String(p.code || '').trim()
    if (!code) continue
    
    const label = `${p.name || code} (${code})`
    const item = { code, label }
    
    if (code.includes('settings') || code.includes('personal') || code.includes('config') || code.includes('user') || code.includes('subscription') || code.includes('rbac')) {
      settingsItems.push(item)
    } else if (code.includes('analysis') || code.includes('report') || code.includes('technical') || code.includes('batch') || code.includes('single')) {
      analysisItems.push(item)
    } else if (code.includes('database') || code.includes('log') || code.includes('sync') || code.includes('scheduler') || code.includes('cache') || code.includes('stats')) {
      systemItems.push(item)
    } else if (code.includes('dashboard') || code.includes('hot_spot') || code.includes('research') || code.includes('tasks') || code.includes('favorites') || code.includes('paper') || code.includes('about')) {
      coreItems.push(item)
    } else {
      otherItems.push(item)
    }
  }
  
  if (settingsItems.length) {
    groups.push({ key: 'settings', title: '设置管理权限', items: settingsItems })
  }
  
  if (analysisItems.length) {
    groups.push({ key: 'analysis', title: '分析功能权限', items: analysisItems })
  }
  
  if (systemItems.length) {
    groups.push({ key: 'system', title: '系统管理权限', items: systemItems })
  }
  
  if (coreItems.length) {
    groups.push({ key: 'core', title: '核心功能权限', items: coreItems })
  }
  
  if (otherItems.length) {
    groups.push({ key: 'other', title: '其他权限', items: otherItems })
  }

  return groups
})

const isMenuChecked = (menu: any) => {
  if (!menu.children || menu.children.length === 0) {
    // 没有子菜单，检查自己的权限
    return menu.permissions.length > 0 && roleForm.value.permission_codes.includes(menu.permissions[0])
  }
  
  // 有子菜单，检查所有子权限是否都被选中
  const allChildPerms = menu.children
    .filter((child: any) => child.permissions.length > 0)
    .flatMap((child: any) => child.permissions)
  
  if (allChildPerms.length === 0) return false
  
  return allChildPerms.every((perm: any) => roleForm.value.permission_codes.includes(perm))
}

const isMenuIndeterminate = (menu: any) => {
  if (!menu.children || menu.children.length === 0) {
    return false
  }
  
  // 检查是否有部分子权限被选中
  const allChildPerms = menu.children
    .filter((child: any) => child.permissions.length > 0)
    .flatMap((child: any) => child.permissions)
  
  if (allChildPerms.length === 0) return false
  
  const checkedPerms = allChildPerms.filter((perm: any) => roleForm.value.permission_codes.includes(perm))
  
  return checkedPerms.length > 0 && checkedPerms.length < allChildPerms.length
}

const onMenuCheckChange = (menu: any, checked: boolean) => {
  if (!menu.children || menu.children.length === 0) {
    // 没有子菜单，直接切换自己的权限
    if (menu.permissions.length > 0) {
      const perm = menu.permissions[0]
      if (checked) {
        if (!roleForm.value.permission_codes.includes(perm)) {
          roleForm.value.permission_codes.push(perm)
        }
      } else {
        const index = roleForm.value.permission_codes.indexOf(perm)
        if (index > -1) {
          roleForm.value.permission_codes.splice(index, 1)
        }
      }
    }
  } else {
    // 有子菜单，联动所有子权限
    const allChildPerms = menu.children
      .filter((child: any) => child.permissions.length > 0)
      .flatMap((child: any) => child.permissions)
    
    if (checked) {
      // 勾选父级，添加所有子权限
      allChildPerms.forEach((perm: any) => {
        if (!roleForm.value.permission_codes.includes(perm)) {
          roleForm.value.permission_codes.push(perm)
        }
      })
    } else {
      // 取消父级，移除所有子权限
      allChildPerms.forEach((perm: any) => {
        const index = roleForm.value.permission_codes.indexOf(perm)
        if (index > -1) {
          roleForm.value.permission_codes.splice(index, 1)
        }
      })
    }
  }
}

// 获取默认勾选的节点keys
const getDefaultCheckedKeys = () => {
  const keys: string[] = []
  
  // 根据权限代码找到对应的节点
  const findNodeByPermission = (nodes: any[], permissionCode: string): any => {
    for (const node of nodes) {
      if ((node.effectivePermissions || node.permissions || []).includes(permissionCode)) {
        return node.code
      }
      if (node.children && node.children.length > 0) {
        const found = findNodeByPermission(node.children, permissionCode)
        if (found) return found
      }
    }
    return null
  }
  
  // 为每个权限代码找到对应的节点
  roleForm.value.permission_codes.forEach(perm => {
    const nodeKey = findNodeByPermission(menuTreeData.value, perm)
    if (nodeKey) {
      keys.push(nodeKey)
    }
  })
  
  return keys
}

// 树形组件引用
const permissionTreeRef = ref()

// 树形勾选事件处理
const onTreeCheck = (data: any, checked: any) => {
  // 获取所有勾选的节点
  const checkedNodes = checked.checkedKeys
  
  // 过滤出有权限的节点
  const permissionCodes: string[] = []
  
  // 递归收集权限代码
  const collectPermissions = (nodes: any[]) => {
    nodes.forEach(node => {
      if (node.effectivePermissions && node.effectivePermissions.length > 0) {
        permissionCodes.push(...node.effectivePermissions)
      } else if (node.permissions && node.permissions.length > 0) {
        permissionCodes.push(...node.permissions)
      }
      if (node.children && node.children.length > 0) {
        collectPermissions(node.children)
      }
    })
  }
  
  // 从勾选的节点中收集权限
  const checkedData = checkedNodes.map((key: string) => {
    return findNodeByKey(filteredMenuTreeData.value, key)
  }).filter(Boolean)
  
  collectPermissions(checkedData)
  
  // 更新角色表单
  roleForm.value.permission_codes = permissionCodes
}

// 根据key查找节点
const findNodeByKey = (nodes: any[], key: string): any => {
  for (const node of nodes) {
    if (node.code === key) {
      return node
    }
    if (node.children && node.children.length > 0) {
      const found = findNodeByKey(node.children, key)
      if (found) return found
    }
  }
  return null
}

const filteredMenuTreeData = computed<MenuPermissionNode[]>(() => {
  const q = String(permissionSearch.value || '').trim().toLowerCase()
  if (!q) return menuTreeData.value
  
  return menuTreeData.value.filter(menu => {
    // 搜索主菜单
    if (menu.name.toLowerCase().includes(q)) return true
    
    // 搜索子菜单
    if (menu.children) {
      const filteredChildren = menu.children.filter((child: MenuPermissionNode) => 
        child.name.toLowerCase().includes(q)
      )
      if (filteredChildren.length > 0) {
        // 返回带有过滤后子菜单的菜单
        return {
          ...menu,
          children: filteredChildren
        }
      }
    }
    
    return false
  }).map(menu => {
      // 如果有子菜单且搜索有内容，返回过滤后的子菜单
    if (menu.children && q) {
      const filteredChildren = menu.children.filter((child: MenuPermissionNode) => 
        child.name.toLowerCase().includes(q)
      )
      return {
        ...menu,
        children: filteredChildren
      }
    }
    return menu
  })
})

const buildMenuTree = (menus: RbacMenuDoc[]): RbacMenuDoc[] => {
  const sortMenus = (items: RbacMenuDoc[]): RbacMenuDoc[] => {
    return items.sort((a, b) => {
      const orderDiff = (a.sort_order ?? 0) - (b.sort_order ?? 0)
      if (orderDiff !== 0) return orderDiff
      return (a.title || '').localeCompare(b.title || '', 'zh-Hans-CN')
    })
  }

  const menuMap = new Map<string, RbacMenuDoc>()
  const rootMenus: RbacMenuDoc[] = []
  const getMenuId = (menu: RbacMenuDoc) => String(menu._id || menu.id || '').trim()

  menus.forEach(menu => {
    const menuId = getMenuId(menu)
    if (menuId) {
      menuMap.set(menuId, { ...menu, _id: menuId, children: [] })
    }
  })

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

const toPermissionNode = (menu: RbacMenuDoc, inheritedPermissions: string[] = []): MenuPermissionNode => {
  const ownPermissions = menu.permissions || []
  const safeInheritedPermissions = Array.isArray(inheritedPermissions) ? inheritedPermissions : []
  const effectivePermissions = Array.from(new Set([...safeInheritedPermissions, ...ownPermissions]))
  const children = (menu.children || []).map((child) => toPermissionNode(child, effectivePermissions))
  return {
    code: menu.index,
    name: menu.title,
    description: `${menu.title}菜单`,
    icon: menu.icon ? resolveIcon(menu.icon) : undefined,
    permissions: ownPermissions,
    effectivePermissions,
    children: children.length > 0 ? children : undefined
  }
}

const menuTreeData = computed<MenuPermissionNode[]>(() => {
  return buildMenuTree(menuItems.value).map((menu) => toPermissionNode(menu))
})

const flatMenuData = computed<MenuPermissionNode[]>(() => {
  return menuItems.value.map((menu) => toPermissionNode({ ...menu, children: undefined }))
})

const displayedMenuData = computed<MenuPermissionNode[]>(() => {
  return menuTreeData.value.length > 0 ? menuTreeData.value : flatMenuData.value
})

const addCustomPerm = () => {
  const code = String(customPermCode.value || '').trim()
  if (!code) return
  const cur = new Set<string>(roleForm.value.permission_codes || [])
  cur.add(code)
  roleForm.value.permission_codes = Array.from(cur)
  customPermCode.value = ''
}

const groupAllItemsByKey = computed(() => {
  const map = new Map<string, CatalogItem[]>()
  for (const g of permissionCatalog.value) {
    map.set(g.key, g.items)
  }
  return map
})

const getGroupAllCodes = (key: string): string[] => {
  return (groupAllItemsByKey.value.get(key) || []).map(i => i.code).filter(Boolean)
}

const selectGroupAllPerms = (key: string) => {
  const cur = new Set<string>(roleForm.value.permission_codes || [])
  for (const c of getGroupAllCodes(key)) cur.add(c)
  roleForm.value.permission_codes = Array.from(cur)
}

const clearGroupAllPerms = (key: string) => {
  const rm = new Set<string>(getGroupAllCodes(key))
  roleForm.value.permission_codes = (roleForm.value.permission_codes || []).filter(c => !rm.has(c))
}

const clearGroupAllPerms2 = (key: string) => {
  const rm = new Set<string>(getGroupAllCodes(key))
  roleForm.value.permission_codes = (roleForm.value.permission_codes || []).filter(c => !rm.has(c))
}

const extractMenusFromResponse = (res: any): RbacMenuDoc[] => {
  const candidates = [
    res?.data?.menus,
    res?.menus,
    res?.data?.data?.menus
  ]

  for (const candidate of candidates) {
    if (Array.isArray(candidate)) {
      return candidate as RbacMenuDoc[]
    }
  }

  throw new Error('菜单接口返回格式异常')
}

async function loadMenuData() {
  menuLoadError.value = ''
  const res = await rbacApi.listMenus(true)
  menuItems.value = extractMenusFromResponse(res)
}

const roleDialogTitle = computed(() => (roleFormMode.value === 'create' ? '新增角色' : '编辑角色'))

async function reloadAll() {
  reloadLoading.value = true
  try {
    const [pRes, rRes] = await Promise.all([
      rbacApi.listPermissions(), 
      rbacApi.listRoles()
    ])
    permissions.value = (pRes.data.permissions || []) as any
    roles.value = (rRes.data.roles || []) as any
    
    if (selectedRole.value) {
      const next = roles.value.find(r => r.code === selectedRole.value?.code) || null
      selectedRole.value = next
    }
    
    await loadMenuData()
  } catch (e: any) {
    menuItems.value = []
    menuLoadError.value = e?.message || '加载菜单失败'
    ElMessage.error(e?.message || '加载失败')
  } finally {
    reloadLoading.value = false
  }
}

async function onBootstrap() {
  bootstrapLoading.value = true
  try {
    await rbacApi.bootstrap()
    ElMessage.success('初始化完成')
    await reloadAll()
  } catch (e: any) {
    ElMessage.error(e?.message || '初始化失败')
  } finally {
    bootstrapLoading.value = false
  }
}

function onRoleRowClick(row: RbacRoleDoc) {
  selectedRole.value = row
}

function openCreateRole() {
  roleFormMode.value = 'create'
  roleForm.value = { code: '', name: '', description: null, permission_codes: [] }
  permissionSearch.value = ''
  customPermCode.value = ''
  permCollapseActive.value = ['app', 'admin']
  roleDialogVisible.value = true
}

function openEditRole() {
  if (!selectedRole.value) return
  roleFormMode.value = 'edit'
  roleForm.value = {
    code: selectedRole.value.code,
    name: selectedRole.value.name,
    description: (selectedRole.value.description ?? null) as any,
    permission_codes: Array.isArray(selectedRole.value.permission_codes) ? [...selectedRole.value.permission_codes] : []
  }
  permissionSearch.value = ''
  customPermCode.value = ''
  permCollapseActive.value = ['app', 'admin']
  roleDialogVisible.value = true
}

async function onSaveRole() {
  if (!roleForm.value.code.trim()) {
    ElMessage.error('请填写 code')
    return
  }
  if (!roleForm.value.name.trim()) {
    ElMessage.error('请填写名称')
    return
  }

  roleSaveLoading.value = true
  try {
    if (roleFormMode.value === 'create') {
      await rbacApi.createRole({
        code: roleForm.value.code.trim(),
        name: roleForm.value.name.trim(),
        description: roleForm.value.description?.trim() || null,
        permission_codes: roleForm.value.permission_codes
      })
    } else {
      await rbacApi.updateRole(roleForm.value.code.trim(), {
        name: roleForm.value.name.trim(),
        description: roleForm.value.description?.trim() || null,
        permission_codes: roleForm.value.permission_codes
      })
    }
    ElMessage.success('已保存')
    roleDialogVisible.value = false
    await reloadAll()
    
    // 如果当前用户修改了自己的角色权限，需要刷新菜单
    const authStoreInstance = useAuthStore()
    if (authStoreInstance.isAuthenticated) {
      const { useMenuStore } = await import('@/stores/menu')
      const menuStore = useMenuStore()
      await menuStore.fetchUserMenus()
    }
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败')
  } finally {
    roleSaveLoading.value = false
  }
}

function formatUserLabel(u: any) {
  const username = String(u?.username || '')
  const email = String(u?.email || '')
  const id = String(u?.id || u?._id || '')
  if (username && email) return `${username} <${email}> (${id})`
  if (username) return `${username} (${id})`
  if (email) return `${email} (${id})`
  return id
}

async function onUserSearch(keyword: string) {
  userSearchLoading.value = true
  try {
    const res = await authApi.listUsers({ skip: 0, limit: 50, query: (keyword || '').trim() || undefined })
    userOptions.value = (res.data.users || []) as any
  } catch (e: any) {
    ElMessage.error(e?.message || '搜索用户失败')
  } finally {
    userSearchLoading.value = false
  }
}

async function onAssignUserChange(val: string) {
  const userId = String(val || '').trim()
  if (!userId) {
    assignForm.value.role_codes = []
    return
  }

  try {
    const res = await rbacApi.getUserRoles(userId)
    assignForm.value.role_codes = (res.data.role_codes || []) as any
  } catch (e: any) {
    ElMessage.error(e?.message || '加载用户角色失败')
  }
}

async function onAssignRoles() {
  if (!assignForm.value.user_id.trim()) {
    ElMessage.error('请选择用户')
    return
  }

  assignLoading.value = true
  try {
    await rbacApi.assignRoles({
      user_id: assignForm.value.user_id.trim(),
      role_codes: assignForm.value.role_codes
    })
    ElMessage.success('已保存')
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败')
  } finally {
    assignLoading.value = false
  }
}

onMounted(async () => {
  await reloadAll()
  await onUserSearch('')
})
</script>

<style scoped>
.rbac-management {
  padding: 12px;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.title {
  font-size: 16px;
  font-weight: 600;
}

.card-title {
  font-weight: 600;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-actions {
  display: flex;
  gap: 8px;
}

.card-help-text {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}

.menu-load-alert {
  margin-bottom: 12px;
}

.menu-icon {
  margin-right: 8px;
  font-size: 14px;
}

.permission-panel {
  min-height: 420px;
  border: 1px solid var(--el-border-color-light);
  border-radius: 8px;
  padding: 12px;
  background: var(--el-fill-color-blank);
}

.permission-display-tree {
  background: transparent;
}

.permission-display-node {
  width: 100%;
  min-height: 32px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.permission-display-main {
  display: flex;
  align-items: center;
  min-width: 0;
}

.permission-display-name {
  font-weight: 500;
}

.perm-code {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-left: 8px;
  text-align: right;
}

.permission-tree {
  max-height: 300px;
  overflow-y: auto;
  border: 1px solid var(--el-border-color-light);
  border-radius: 4px;
  padding: 8px;
}

.tree-node {
  display: flex;
  align-items: center;
  font-size: 14px;
}

.tree-icon {
  margin-right: 8px;
  font-size: 16px;
}

.tree-label {
  font-weight: 500;
}

.tree-perm {
  color: var(--el-text-color-secondary);
  font-size: 12px;
  margin-left: 8px;
}

.role-detail {
  margin-top: 12px;
}

.role-detail-title {
  margin-bottom: 8px;
  font-weight: 600;
}

.perm-tag {
  margin-right: 6px;
  margin-bottom: 6px;
}

.assign-card {
  margin-top: 12px;
}

.perm-catalog {
  width: 100%;
}

.perm-catalog-toolbar {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 8px;
}

.perm-catalog-toolbar-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.perm-catalog-add {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 8px;
}

.perm-catalog-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 16px;
  padding: 6px 0;
}

.perm-catalog-group-actions {
  margin-left: 10px;
  display: inline-flex;
  gap: 6px;
}

.perm-catalog-count {
  margin-left: 6px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.perm-catalog-footer {
  margin-top: 8px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
</style>
