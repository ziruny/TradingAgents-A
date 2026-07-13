// 🔥 直接从本地导入，避免跨目录引用
import moduleRegistry from './module_registry.json'

export type AppPermissionKey =
  | 'dashboard'
  | 'analysis'
  | 'reports'
  | 'tasks'
  | 'favorites'
  | 'hot_spot'
  | 'paper'
  | 'about'
  // 设置相关权限从菜单自动生成
  | 'settings'
  | 'settings_personal'
  | 'settings_config'
  | 'settings_admin'
  // 其他模块权限从 module_registry.json 加载
  | string & {} // 允许其他权限

export interface AppPermissionDefinition {
  key: AppPermissionKey
  code: string
  name: string
  description?: string
}

export const APP_PERMISSIONS: AppPermissionDefinition[] = ((moduleRegistry as any)
  .appPermissions || []) as AppPermissionDefinition[]

export const appPermByKey = (key: AppPermissionKey): AppPermissionDefinition | undefined =>
  APP_PERMISSIONS.find(p => p.key === key)

export const appPermCode = (key: AppPermissionKey): string => {
  const found = appPermByKey(key)
  return found?.code || `app.${String(key)}.access`
}
