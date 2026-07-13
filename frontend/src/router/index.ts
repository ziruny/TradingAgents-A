import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { nextTick } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useAppStore } from '@/stores/app'
import { ElMessage } from 'element-plus'
import { SIDEBAR_MENU } from '@/constants/sidebarMenu'
import { appPermCode } from '@/constants/permissionRegistry'
import NProgress from 'nprogress'
import 'nprogress/nprogress.css'

type SettingsRouteDef = {
  name: string
  component: () => Promise<any>
  title: string
}

const SETTINGS_ROUTE_DEFS: Record<string, SettingsRouteDef> = {
  '/settings': {
    name: 'SettingsHome',
    component: () => import('@/views/Settings/index.vue'),
    title: '设置'
  },
  '/settings/personal': {
    name: 'PersonalSettings',
    component: () => import('@/views/Settings/index.vue'),
    title: '个人设置'
  },
  '/settings/config': {
    name: 'ConfigManagement',
    component: () => import('@/views/Settings/ConfigManagement.vue'),
    title: '配置管理'
  },
  '/settings/cache': {
    name: 'CacheManagement',
    component: () => import('@/views/Settings/CacheManagement.vue'),
    title: '缓存管理'
  },
  '/settings/database': {
    name: 'DatabaseManagement',
    component: () => import('@/views/System/DatabaseManagement.vue'),
    title: '数据库管理'
  },
  '/settings/logs': {
    name: 'OperationLogs',
    component: () => import('@/views/System/OperationLogs.vue'),
    title: '操作日志'
  },
  '/settings/system-logs': {
    name: 'LogManagement',
    component: () => import('@/views/System/LogManagement.vue'),
    title: '系统日志'
  },
  '/settings/sync': {
    name: 'MultiSourceSync',
    component: () => import('@/views/System/MultiSourceSync.vue'),
    title: '多数据源同步'
  },
  '/settings/scheduler': {
    name: 'SchedulerManagement',
    component: () => import('@/views/System/SchedulerManagement.vue'),
    title: '定时任务'
  },
  '/settings/users': {
    name: 'UserManagement',
    component: () => import('@/views/Settings/UserManagement.vue'),
    title: '用户管理'
  },
  '/settings/subscriptions': {
    name: 'SubscriptionManagement',
    component: () => import('@/views/Settings/SubscriptionManagement.vue'),
    title: '订阅管理'
  },
  '/settings/rbac': {
    name: 'RbacManagement',
    component: () => import('@/views/Settings/RbacManagement.vue'),
    title: 'RBAC 管理'
  },
  '/settings/menus': {
    name: 'MenuManagement',
    component: () => import('@/views/Settings/MenuManagement.vue'),
    title: '菜单管理'
  },
}

const getPathname = (fullIndex: string): string => {
  return String(fullIndex).split('?')[0]
}

const findSettingsMenuNode = () => {
  return SIDEBAR_MENU.find(n => n.type === 'group' && n.index === '/settings')
}

const buildSettingsChildrenFromMenu = (): RouteRecordRaw[] => {
  const settingsNode = findSettingsMenuNode()
  if (!settingsNode || !settingsNode.children) {
    return []
  }

  const byPath = new Map<
    string,
    {
      title: string
      requiredPermissions: string[]
      adminOnly: boolean
    }
  >()

  const walk = (nodes: any[], inheritedReq: string[] = [], inheritedAdminOnly = false) => {
    for (const n of nodes) {
      const nextReq = [...inheritedReq, ...((n.requiredPermissions as string[] | undefined) || [])].filter(Boolean)
      const nextAdminOnly = Boolean(inheritedAdminOnly || n.adminOnly)

      if (n.type === 'group') {
        if (n.children) walk(n.children, nextReq, nextAdminOnly)
        continue
      }

      const pathname = getPathname(n.index)
      if (!pathname.startsWith('/settings')) continue

      const cur = byPath.get(pathname)
      if (!cur) {
        byPath.set(pathname, {
          title: n.title,
          requiredPermissions: nextReq,
          adminOnly: nextAdminOnly
        })
      } else {
        // merge (keep the strictest)
        byPath.set(pathname, {
          title: cur.title || n.title,
          requiredPermissions: Array.from(new Set([...cur.requiredPermissions, ...nextReq])).filter(Boolean),
          adminOnly: Boolean(cur.adminOnly || nextAdminOnly)
        })
      }
    }
  }

  // include root permission inheritance from settings node itself
  const rootReq = (settingsNode.requiredPermissions || []).filter(Boolean)
  // 子路由不继承 /settings 的根权限，只在根页生效
  walk(settingsNode.children, [], Boolean(settingsNode.adminOnly))

  // ensure /settings exists for SettingsHome
  if (!byPath.has('/settings')) {
    byPath.set('/settings', {
      title: '设置',
      requiredPermissions: rootReq,
      adminOnly: Boolean(settingsNode.adminOnly)
    })
  }

  const children: RouteRecordRaw[] = []
  for (const [pathname, metaInfo] of byPath.entries()) {
    const def = SETTINGS_ROUTE_DEFS[pathname]
    if (!def) continue
    const childPath = pathname === '/settings' ? '' : pathname.replace('/settings/', '')
    children.push({
      path: childPath,
      name: def.name,
      component: def.component,
      meta: {
        title: def.title || metaInfo.title,
        requiresAuth: true,
        ...(metaInfo.requiredPermissions.length > 0 ? { requiredPermissions: metaInfo.requiredPermissions } : {}),
        ...(metaInfo.adminOnly ? { adminOnly: true } : {})
      } as any
    })
  }

  // stable order (so routes diff stays stable)
  const order = Object.keys(SETTINGS_ROUTE_DEFS)
  children.sort((a, b) => {
    const aPath = a.path ? `/settings/${a.path}` : '/settings'
    const bPath = b.path ? `/settings/${b.path}` : '/settings'
    return order.indexOf(aPath) - order.indexOf(bPath)
  })

  return children
}

const SETTINGS_CHILDREN: RouteRecordRaw[] = buildSettingsChildrenFromMenu()

// 配置NProgress
NProgress.configure({
  showSpinner: false,
  minimum: 0.2,
  easing: 'ease',
  speed: 500
})

// 路由配置
const routes: RouteRecordRaw[] = [
  {
    path: '/',
    redirect: '/dashboard'
  },
  // 兼容文档链接：将 /paper/<name>.md 重定向到学习中心文章路由
  {
    path: '/paper/:name.md',
    name: 'PaperMdRedirect',
    redirect: (to) => `/learning/article/${to.params.name as string}`,
    meta: { title: '文档跳转', hideInMenu: true, requiresAuth: false }
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/layouts/BasicLayout.vue'),
    meta: {
      title: '仪表板',
      icon: 'Dashboard',
      requiresAuth: true,
      transition: 'fade'
    },
    children: [
      {
        path: '',
        name: 'DashboardHome',
        component: () => import('@/views/Dashboard/index.vue'),
        meta: {
          title: '仪表板',
          requiresAuth: true,
          requiredPermissions: ['app.dashboard.access']
        }
      }
    ]
  },
  {
    path: '/favorites',
    name: 'Favorites',
    component: () => import('@/layouts/BasicLayout.vue'),
    meta: {
      title: '我的自选股',
      icon: 'Star',
      requiresAuth: true,
      requiredPermissions: ['app.favorites.access'],
      transition: 'slide-up'
    },
    children: [
      {
        path: '',
        name: 'FavoritesHome',
        component: () => import('@/views/Favorites/index.vue'),
        meta: {
          title: '我的自选股',
          requiresAuth: true,
          requiredPermissions: ['app.favorites.access']
        }
      }
    ]
  },
  {
    path: '/hot-spot',
    name: 'HotSpot',
    component: () => import('@/layouts/BasicLayout.vue'),
    meta: {
      title: '热点捕捉',
      icon: 'TrendCharts',
      requiresAuth: true,
      requiredPermissions: ['app.hot_spot.access'],
      transition: 'slide-up'
    },
    children: [
      {
        path: '',
        name: 'HotSpotPush',
        component: () => import('@/views/HotSpot/HotSpotPush.vue'),
        meta: {
          title: '热点捕捉',
          requiresAuth: true,
          requiredPermissions: ['app.hot_spot.access']
        }
      },
      {
        path: 'news-analysis/:analysisId',
        name: 'NewsAnalysisDetail',
        component: () => import('@/views/HotSpot/NewsAnalysisDetail.vue'),
        meta: {
          title: '新闻分析详情',
          requiresAuth: true,
          requiredPermissions: ['app.hot_spot.access']
        }
      }
    ]
  },
  // 旧 /smart-analysis 重定向到智能投研
  {
    path: '/smart-analysis',
    redirect: '/research-assistant'
  },
  {
    path: '/research-assistant',
    name: 'ResearchAssistant',
    component: () => import('@/layouts/BasicLayout.vue'),
    meta: {
      title: '智能投研',
      icon: 'ChatLineSquare',
      requiresAuth: true,
      requiredPermissions: ['app.research.access'],
      transition: 'slide-up'
    },
    children: [
      {
        path: '',
        name: 'ResearchAssistantHome',
        component: () => import('@/views/ResearchAssistant/index.vue'),
        meta: {
          title: '智能投研',
          requiresAuth: true,
          requiredPermissions: ['app.research.access']
        }
      }
    ]
  },
  {
    path: '/learning',
    name: 'Learning',
    component: () => import('@/layouts/BasicLayout.vue'),
    meta: {
      title: '学习中心',
      icon: 'Reading',
      requiresAuth: false,
      transition: 'fade'
    },
    children: [
      {
        path: '',
        name: 'LearningHome',
        component: () => import('@/views/Learning/index.vue'),
        meta: {
          title: '学习中心',
          requiresAuth: false
        }
      },
      {
        path: ':category',
        name: 'LearningCategory',
        component: () => import('@/views/Learning/Category.vue'),
        meta: {
          title: '学习分类',
          requiresAuth: false
        }
      },
      {
        path: 'article/:id',
        name: 'LearningArticle',
        component: () => import('@/views/Learning/Article.vue'),
        meta: {
          title: '文章详情',
          requiresAuth: false
        }
      }
    ]
  },
  {
    path: '/stocks',
    name: 'Stocks',
    component: () => import('@/layouts/BasicLayout.vue'),
    meta: {
      title: '股票详情',
      icon: 'TrendCharts',
      requiresAuth: true,
      hideInMenu: true,
      transition: 'fade'
    },
    children: [
      {
        path: ':code',
        name: 'StockDetail',
        component: () => import('@/views/Stocks/Detail.vue'),
        meta: {
          title: '股票详情',
          requiresAuth: true,
          hideInMenu: true,
          transition: 'fade'
        }
      }
    ]
  },

  {
    path: '/settings',
    name: 'Settings',
    component: () => import('@/layouts/BasicLayout.vue'),
    meta: {
      title: '设置',
      icon: 'Setting',
      requiresAuth: true,
      requiredPermissions: [appPermCode('settings')],
      transition: 'slide-left'
    },
    children: SETTINGS_CHILDREN
  },

  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Auth/Login.vue'),
    meta: {
      title: '登录',
      hideInMenu: true,
      transition: 'fade'
    }
  },

  {
    path: '/about',
    name: 'About',
    component: () => import('@/views/About/index.vue'),
    meta: {
      title: '关于',
      icon: 'InfoFilled',
      requiresAuth: true,
      requiredPermissions: [appPermCode('about')],
      transition: 'fade'
    }
  },
  {
    path: '/paper',
    name: 'PaperTrading',
    component: () => import('@/layouts/BasicLayout.vue'),
    meta: {
      title: '模拟交易',
      icon: 'CreditCard',
      requiresAuth: true,
      requiredPermissions: ['app.paper.access'],
      transition: 'slide-up'
    },
    children: [
      {
        path: '',
        name: 'PaperTradingHome',
        component: () => import('@/views/PaperTrading/index.vue'),
        meta: {
          title: '模拟交易',
          requiresAuth: true,
          requiredPermissions: ['app.paper.access']
        }
      }
    ]
  },

  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/Error/404.vue'),
    meta: {
      title: '页面不存在',
      hideInMenu: true,
      requiresAuth: true
    }
  }
]

// 创建路由实例
const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior(_to, _from, savedPosition) {
    if (savedPosition) {
      return savedPosition
    } else {
      return { top: 0 }
    }
  }
})

// 全局前置守卫
router.beforeEach(async (to, _from, next) => {
  // 开始进度条
  NProgress.start()

  const authStore = useAuthStore()
  const appStore = useAppStore()

  // 设置页面标题
  const title = to.meta.title as string
  if (title) {
    document.title = `${title} - 智投罗盘`
  }

  // 检查是否需要认证
  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    // 保存原始路径，登录后跳转
    authStore.setRedirectPath(to.fullPath)
    next('/login')
    return
  }

  // 如果需要认证且已登录，确保权限已加载（用于菜单/守卫）
  if (to.meta.requiresAuth && authStore.isAuthenticated && authStore.permissions.length === 0) {
    try {
      await authStore.fetchUserPermissions()
    } catch {
      // ignore
    }
  }

  // RBAC 路由权限检查（只检查目标路由的权限，不继承父路由权限）
  // 🔥 修复：只检查最后一个匹配路由（目标路由）的权限，避免强制继承父路由权限
  const targetRoute = to.matched[to.matched.length - 1]
  const required = ((targetRoute?.meta as any)?.requiredPermissions as string[] | undefined) || []

  const adminOnly = to.matched.some(r => Boolean((r.meta as any).adminOnly))

  if (to.meta.requiresAuth && required.length > 0) {
    // Compatibility: if user has no RBAC permissions assigned yet, allow app.* routes.
    // Keep admin.* strict.
    if (authStore.permissions.length === 0) {
      const allApp = required.every(p => String(p).startsWith('app.'))
      if (allApp) {
        next()
        return
      }
    }

    const ok = required.every((p) => authStore.hasPermission(p))
    if (!ok) {
      ElMessage.error('权限不足，无法访问该页面')
      next(false)
      return
    }
  }

  if (to.meta.requiresAuth && adminOnly && !authStore.isAdmin) {
    ElMessage.error('权限不足，无法访问该页面')
    next(false)
    return
  }



  // 如果已登录且访问登录页，重定向到仪表板
  if (authStore.isAuthenticated && to.name === 'Login') {
    next('/dashboard')
    return
  }

  // 更新当前路由信息
  appStore.setCurrentRoute(to)

  next()
})

// 全局后置守卫
router.afterEach((_to, _from) => {
  // 结束进度条
  NProgress.done()

  // 页面切换后的处理
  nextTick(() => {
    // 可以在这里添加页面分析、埋点等逻辑
  })
})

// 路由错误处理
router.onError((error) => {
  console.error('路由错误:', error)
  NProgress.done()
  ElMessage.error('页面加载失败，请重试')
})

export default router

// 导出路由配置供其他地方使用
export { routes }
