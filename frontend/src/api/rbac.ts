import { ApiClient } from './request'

export interface RbacMePermissionsResponse {
  permissions: string[]
}

export interface RbacPermissionDoc {
  _id?: string
  code: string
  name: string
  description?: string | null
}

export interface RbacRoleDoc {
  _id?: string
  code: string
  name: string
  description?: string | null
  permission_codes: string[]
}

export interface RbacAssignRolesRequest {
  user_id: string
  role_codes: string[]
}

// 菜单管理相关接口
export interface RbacMenuDoc {
  id?: string
  _id?: string
  title: string
  index: string
  icon?: string | null
  type: string // 'item' | 'group'
  path?: string | null
  parent_id?: string | null
  permissions: string[]
  sort_order: number
  is_hidden: boolean
  is_enabled: boolean
  created_at?: string
  updated_at?: string
  children?: RbacMenuDoc[]
}

export interface RbacMenuCreateRequest {
  title: string
  index: string
  icon?: string | null
  type: string
  path?: string | null
  parent_id?: string | null
  permissions?: string[]
  sort_order?: number
  is_hidden?: boolean
  is_enabled?: boolean
}

export interface RbacMenuUpdateRequest {
  title?: string | null
  icon?: string | null
  type?: string | null
  path?: string | null
  parent_id?: string | null
  permissions?: string[]
  sort_order?: number
  is_hidden?: boolean
  is_enabled?: boolean
}

export interface RbacUserMenusResponse {
  menus: RbacMenuDoc[] // 树形结构
  flat: RbacMenuDoc[] // 扁平结构
}

export const rbacApi = {
  mePermissions: () => ApiClient.get<RbacMePermissionsResponse>('/api/admin/rbac/me/permissions'),
  bootstrap: () => ApiClient.post('/api/admin/rbac/bootstrap'),

  listPermissions: () => ApiClient.get<{ permissions: RbacPermissionDoc[] }>('/api/admin/rbac/permissions'),
  upsertPermission: (data: { code: string; name: string; description?: string | null }) =>
    ApiClient.post<RbacPermissionDoc>('/api/admin/rbac/permissions', data),

  listRoles: () => ApiClient.get<{ roles: RbacRoleDoc[] }>('/api/admin/rbac/roles'),
  createRole: (data: { code: string; name: string; description?: string | null; permission_codes: string[] }) =>
    ApiClient.post<RbacRoleDoc>('/api/admin/rbac/roles', data),
  updateRole: (roleCode: string, data: { name?: string; description?: string | null; permission_codes?: string[] }) =>
    ApiClient.patch<RbacRoleDoc>(`/api/admin/rbac/roles/${roleCode}`, data),

  getUserRoles: (userId: string) => ApiClient.get<{ user_id: string; role_codes: string[] }>(`/api/admin/rbac/users/${userId}/roles`),
  assignRoles: (data: RbacAssignRolesRequest) => ApiClient.post('/api/admin/rbac/users/assign-roles', data),

  // 菜单管理API
  listMenus: (includeHidden?: boolean) => 
    ApiClient.get<{ menus: RbacMenuDoc[] }>(`/api/admin/rbac/menus${includeHidden ? '?include_hidden=true' : ''}`),
  createMenu: (data: RbacMenuCreateRequest) =>
    ApiClient.post<RbacMenuDoc>('/api/admin/rbac/menus', data),
  updateMenu: (menuId: string, data: RbacMenuUpdateRequest) =>
    ApiClient.patch<RbacMenuDoc>(`/api/admin/rbac/menus/${menuId}`, data),
  deleteMenu: (menuId: string) =>
    ApiClient.delete<{ deleted: boolean }>(`/api/admin/rbac/menus/${menuId}`),
  getMyMenus: () =>
    ApiClient.get<RbacUserMenusResponse>('/api/admin/rbac/me/menus'),
  bootstrapMenus: () =>
    ApiClient.post('/api/admin/rbac/menus/bootstrap')
}
