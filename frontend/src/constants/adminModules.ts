export type AdminModuleKey =
  | 'rbac'
  | 'subscription_plan'
  | 'subscription'
  | 'quota'
  | 'config'

export interface AdminModuleDefinition {
  key: AdminModuleKey
  title: string
  permissionManage: string
  settingsPath?: string
}

// 🔥 直接从本地导入，避免跨目录引用
import moduleRegistry from './module_registry.json'

export const ADMIN_MODULES: AdminModuleDefinition[] = (moduleRegistry as any)
  .adminModules as AdminModuleDefinition[]

export const adminModuleByKey = (key: AdminModuleKey): AdminModuleDefinition | undefined =>
  ADMIN_MODULES.find(m => m.key === key)
