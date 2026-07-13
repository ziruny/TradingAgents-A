<template>
  <div class="menu-management">
    <div class="header">
      <div class="title">菜单管理</div>
      <div class="actions">
        <el-button type="primary" :loading="bootstrapLoading" @click="onBootstrap">重新导入菜单</el-button>
        <el-button :loading="reloadLoading" @click="reloadAll">刷新</el-button>
      </div>
    </div>

    <el-row :gutter="12">
      <el-col :span="12">
        <el-card>
          <template #header>
            <div class="card-header">
              <div class="card-title">菜单列表</div>
              <div class="card-actions">
                <el-button size="small" @click="openCreateMenu">新增</el-button>
                <el-button size="small" :disabled="!selectedMenu" @click="openEditMenu">编辑</el-button>
                <el-button size="small" :disabled="!selectedMenu" @click="deleteMenu" type="danger">删除</el-button>
              </div>
            </div>
          </template>
          <el-table
            :data="menus"
            size="small"
            height="420"
            v-loading="reloadLoading"
            @row-click="onMenuRowClick"
            row-key="_id"
            :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
          >
            <el-table-column prop="title" label="标题" min-width="120" />
            <el-table-column prop="index" label="路径" min-width="150" />
            <el-table-column prop="type" label="类型" width="80">
              <template #default="{ row }">
                <el-tag :type="row.type === 'group' ? 'info' : 'success'" size="small">
                  {{ row.type === 'group' ? '分组' : '菜单' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="icon" label="图标" width="80" />
            <el-table-column prop="sort_order" label="排序" width="60" />
            <el-table-column label="状态" width="80">
              <template #default="{ row }">
                <el-tag :type="row.is_enabled ? 'success' : 'danger'" size="small">
                  {{ row.is_enabled ? '启用' : '禁用' }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <el-col :span="12">
        <el-card>
          <template #header>
            <div class="card-header">
              <div class="card-title">菜单详情</div>
            </div>
          </template>
          <div v-if="selectedMenu" class="menu-details">
            <el-descriptions :column="2" size="small" border>
              <el-descriptions-item label="标题">{{ selectedMenu.title }}</el-descriptions-item>
              <el-descriptions-item label="路径">{{ selectedMenu.index }}</el-descriptions-item>
              <el-descriptions-item label="类型">
                <el-tag :type="selectedMenu.type === 'group' ? 'info' : 'success'" size="small">
                  {{ selectedMenu.type === 'group' ? '分组' : '菜单' }}
                </el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="图标">{{ selectedMenu.icon || '-' }}</el-descriptions-item>
              <el-descriptions-item label="组件路径">{{ selectedMenu.path || '-' }}</el-descriptions-item>
              <el-descriptions-item label="排序">{{ selectedMenu.sort_order }}</el-descriptions-item>
              <el-descriptions-item label="状态">
                <el-tag :type="selectedMenu.is_enabled ? 'success' : 'danger'" size="small">
                  {{ selectedMenu.is_enabled ? '启用' : '禁用' }}
                </el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="隐藏">
                <el-tag :type="selectedMenu.is_hidden ? 'warning' : 'info'" size="small">
                  {{ selectedMenu.is_hidden ? '隐藏' : '显示' }}
                </el-tag>
              </el-descriptions-item>
            </el-descriptions>
            
            <div class="permissions-section" style="margin-top: 16px;">
              <h4>权限要求</h4>
              <div v-if="selectedMenu.permissions && selectedMenu.permissions.length > 0">
                <el-tag v-for="perm in selectedMenu.permissions" :key="perm" size="small" style="margin: 2px;">
                  {{ perm }}
                </el-tag>
              </div>
              <div v-else>
                <el-text type="info" size="small">无权限要求</el-text>
              </div>
            </div>
          </div>
          <div v-else class="no-selection">
            <el-empty description="请选择一个菜单项查看详情" />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 创建/编辑菜单对话框 -->
    <el-dialog
      v-model="menuDialogVisible"
      :title="isEditing ? '编辑菜单' : '创建菜单'"
      width="600px"
      @close="resetMenuForm"
    >
      <el-form
        ref="menuFormRef"
        :model="menuForm"
        :rules="menuFormRules"
        label-width="100px"
        size="small"
      >
        <el-form-item label="标题" prop="title">
          <el-input v-model="menuForm.title" placeholder="请输入菜单标题" />
        </el-form-item>
        <el-form-item label="路径" prop="index">
          <el-input v-model="menuForm.index" placeholder="请输入菜单路径，如：/settings/personal" />
        </el-form-item>
        <el-form-item label="类型" prop="type">
          <el-radio-group v-model="menuForm.type">
            <el-radio label="item">菜单项</el-radio>
            <el-radio label="group">分组</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="图标" prop="icon">
          <el-input v-model="menuForm.icon" placeholder="请输入图标名称" />
        </el-form-item>
        <el-form-item label="组件路径" prop="path" v-if="menuForm.type === 'item'">
          <el-input v-model="menuForm.path" placeholder="请输入组件路径，如：/views/Settings/index.vue" />
        </el-form-item>
        <el-form-item label="父菜单" prop="parent_id">
          <el-select v-model="menuForm.parent_id" placeholder="请选择父菜单" clearable>
            <el-option
              v-for="menu in flatMenus"
              :key="menu._id"
              :label="menu.title"
              :value="menu._id || ''"
              :disabled="!!(selectedMenu && menu._id === selectedMenu._id)"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="权限要求">
          <el-select
            v-model="menuForm.permissions"
            multiple
            placeholder="请选择权限要求"
            style="width: 100%"
          >
            <el-option
              v-for="perm in availablePermissions"
              :key="perm.code"
              :label="`${perm.name} (${perm.code})`"
              :value="perm.code"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="menuForm.sort_order" :min="0" :max="999" />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="menuForm.is_enabled" active-text="启用" inactive-text="禁用" />
        </el-form-item>
        <el-form-item label="隐藏">
          <el-switch v-model="menuForm.is_hidden" active-text="隐藏" inactive-text="显示" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="menuDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveMenu" :loading="saveLoading">
          {{ isEditing ? '更新' : '创建' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { rbacApi, type RbacMenuDoc, type RbacMenuCreateRequest, type RbacPermissionDoc } from '@/api/rbac'

// 响应式数据
const menus = ref<RbacMenuDoc[]>([])
const flatMenus = ref<RbacMenuDoc[]>([])
const selectedMenu = ref<RbacMenuDoc | null>(null)
const availablePermissions = ref<RbacPermissionDoc[]>([])

const menuDialogVisible = ref(false)
const isEditing = ref(false)
const saveLoading = ref(false)
const reloadLoading = ref(false)
const bootstrapLoading = ref(false)

const menuFormRef = ref()
const menuForm = reactive<RbacMenuCreateRequest>({
  title: '',
  index: '',
  icon: '',
  type: 'item',
  path: '',
  parent_id: '',
  permissions: [],
  sort_order: 0,
  is_hidden: false,
  is_enabled: true
})

const menuFormRules = {
  title: [{ required: true, message: '请输入菜单标题', trigger: 'blur' }],
  index: [{ required: true, message: '请输入菜单路径', trigger: 'blur' }],
  type: [{ required: true, message: '请选择菜单类型', trigger: 'change' }]
}

const sortMenus = (items: RbacMenuDoc[]): RbacMenuDoc[] => {
  return items.sort((a, b) => {
    const orderDiff = (a.sort_order ?? 0) - (b.sort_order ?? 0)
    if (orderDiff !== 0) return orderDiff
    return (a.title || '').localeCompare(b.title || '', 'zh-Hans-CN')
  })
}

// 计算属性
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

// 方法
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

const reloadAll = async () => {
  reloadLoading.value = true
  try {
    const [menusRes, permsRes] = await Promise.all([
      rbacApi.listMenus(true),
      rbacApi.listPermissions()
    ])
    
    flatMenus.value = extractMenusFromResponse(menusRes)
    menus.value = buildMenuTree(flatMenus.value)
    availablePermissions.value = permsRes.data.permissions
  } catch (error) {
    ElMessage.error('加载菜单数据失败')
  } finally {
    reloadLoading.value = false
  }
}

const onMenuRowClick = (row: RbacMenuDoc) => {
  selectedMenu.value = row
}

const openCreateMenu = () => {
  isEditing.value = false
  resetMenuForm()
  menuDialogVisible.value = true
}

const openEditMenu = () => {
  if (!selectedMenu.value) return
  
  isEditing.value = true
  Object.assign(menuForm, {
    title: selectedMenu.value.title,
    index: selectedMenu.value.index,
    icon: selectedMenu.value.icon || '',
    type: selectedMenu.value.type,
    path: selectedMenu.value.path || '',
    parent_id: selectedMenu.value.parent_id || '',
    permissions: selectedMenu.value.permissions || [],
    sort_order: selectedMenu.value.sort_order,
    is_hidden: selectedMenu.value.is_hidden,
    is_enabled: selectedMenu.value.is_enabled
  })
  menuDialogVisible.value = true
}

const resetMenuForm = () => {
  Object.assign(menuForm, {
    title: '',
    index: '',
    icon: '',
    type: 'item',
    path: '',
    parent_id: '',
    permissions: [],
    sort_order: 0,
    is_hidden: false,
    is_enabled: true
  })
  menuFormRef.value?.resetFields()
}

const saveMenu = async () => {
  if (!menuFormRef.value) return
  
  try {
    await menuFormRef.value.validate()
    saveLoading.value = true
    
    if (isEditing.value && selectedMenu.value) {
      await rbacApi.updateMenu(selectedMenu.value._id!, menuForm)
      ElMessage.success('菜单更新成功')
    } else {
      await rbacApi.createMenu(menuForm)
      ElMessage.success('菜单创建成功')
    }
    
    menuDialogVisible.value = false
    await reloadAll()
  } catch (error) {
    ElMessage.error('保存菜单失败')
  } finally {
    saveLoading.value = false
  }
}

const deleteMenu = async () => {
  if (!selectedMenu.value) return
  
  try {
    await ElMessageBox.confirm('确定要删除这个菜单吗？删除后无法恢复！', '警告', {
      type: 'warning'
    })
    
    await rbacApi.deleteMenu(selectedMenu.value._id!)
    ElMessage.success('菜单删除成功')
    selectedMenu.value = null
    await reloadAll()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除菜单失败')
    }
  }
}

const onBootstrap = async () => {
  try {
    await ElMessageBox.confirm(
      '确定要重新导入菜单吗？这将覆盖现有菜单数据！',
      '警告',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )
    
    bootstrapLoading.value = true
    await rbacApi.bootstrapMenus()
    ElMessage.success('菜单导入成功')
    await reloadAll()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('导入菜单失败')
    }
  } finally {
    bootstrapLoading.value = false
  }
}

// 生命周期
onMounted(() => {
  reloadAll()
})
</script>

<style lang="scss" scoped>
.menu-management {
  .header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 16px;
    
    .title {
      font-size: 18px;
      font-weight: 600;
    }
    
    .actions {
      display: flex;
      gap: 8px;
    }
  }
  
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    
    .card-title {
      font-weight: 600;
    }
    
    .card-actions {
      display: flex;
      gap: 4px;
    }
  }
  
  .menu-details {
    .permissions-section {
      h4 {
        margin: 0 0 8px 0;
        font-size: 14px;
        font-weight: 600;
      }
    }
  }
  
  .no-selection {
    height: 300px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
}
</style>
