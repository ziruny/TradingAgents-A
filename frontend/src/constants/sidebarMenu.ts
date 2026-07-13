import { ADMIN_MODULES } from './adminModules'
import { appPermCode } from './permissionRegistry'

export type SidebarMenuNodeType = 'item' | 'group'

export interface SidebarMenuNode {
  type: SidebarMenuNodeType
  title: string
  index: string
  icon?: string
  requiredPermissions?: string[]
  adminOnly?: boolean
  children?: SidebarMenuNode[]
}

const adminPerm = (key: string): string | undefined => ADMIN_MODULES.find(m => m.key === (key as any))?.permissionManage

export const SIDEBAR_MENU: SidebarMenuNode[] = [
  { type: 'item', title: '仪表板', index: '/dashboard', icon: 'Odometer', requiredPermissions: [appPermCode('dashboard')] },
  { type: 'item', title: '热点捕捉', index: '/hot-spot', icon: 'TrendCharts', requiredPermissions: [appPermCode('hot_spot')] },
  { type: 'item', title: '智能投研', index: '/research-assistant', icon: 'ChatLineSquare', requiredPermissions: ['app.research.access'] },
  // { type: 'item', title: '学习中心', index: '/learning', icon: 'Reading' }, // 暂时隐藏
  { type: 'item', title: '我的自选股', index: '/favorites', icon: 'Star', requiredPermissions: [appPermCode('favorites')] },
  { type: 'item', title: '模拟交易', index: '/paper', icon: 'CreditCard', requiredPermissions: [appPermCode('paper')] },
  {
    type: 'group',
    title: '设置',
    index: '/settings',
    icon: 'Setting',
    requiredPermissions: [appPermCode('settings')],
    children: [
      { type: 'item', title: '个人设置', index: '/settings/personal', requiredPermissions: [appPermCode('settings_personal')] },
      {
        type: 'group',
        title: '系统配置',
        index: '/settings-config',
        requiredPermissions: [appPermCode('settings_config')],
        children: [
          {
            type: 'item',
            title: '配置管理',
            index: '/settings/config',
            requiredPermissions: [adminPerm('config') || 'admin.config.manage']
          },
          { type: 'item', title: '缓存管理', index: '/settings/cache' }
        ]
      },
      {
        type: 'group',
        title: '系统管理',
        index: '/settings-admin',
        requiredPermissions: [appPermCode('settings_admin')],
        children: [
          { type: 'item', title: '用户管理', index: '/settings/users', adminOnly: true },
          {
            type: 'item',
            title: '订阅管理',
            index: '/settings/subscriptions',
            requiredPermissions: [adminPerm('subscription') || 'admin.subscription.manage']
          },
          {
            type: 'item',
            title: 'RBAC 管理',
            index: '/settings/rbac',
            requiredPermissions: [adminPerm('rbac') || 'admin.rbac.manage']
          },
          {
            type: 'item',
            title: '菜单管理',
            index: '/settings/menus',
            requiredPermissions: [adminPerm('rbac') || 'admin.rbac.manage']
          },
          { type: 'item', title: '数据库管理', index: '/settings/database' },
          { type: 'item', title: '操作日志', index: '/settings/logs' },
          { type: 'item', title: '系统日志', index: '/settings/system-logs' },
          { type: 'item', title: '多数据源同步', index: '/settings/sync' },
          { type: 'item', title: '定时任务', index: '/settings/scheduler' },
        ]
      }
    ]
  }
  // { type: 'item', title: '关于', index: '/about', icon: 'InfoFilled', requiredPermissions: [appPermCode('about')] } // 暂时隐藏
]
