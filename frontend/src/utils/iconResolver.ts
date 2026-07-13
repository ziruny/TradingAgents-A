/**
 * 动态解析 Element Plus 图标。
 * 使用 import() 加载全部 293 个图标到 window 全局缓存，
 * resolveIcon() 直接返回组件对象，不依赖全局注册。
 */

const CACHE_KEY = '__EL_ICONS__'

function getCache(): Record<string, any> | null {
  return (window as any)[CACHE_KEY] || null
}

export async function initIconRegistry() {
  if (getCache()) return
  const icons = await import('@element-plus/icons-vue')
  const cache: Record<string, any> = {}
  for (const [key, component] of Object.entries(icons)) {
    if (key !== 'default') {
      cache[key] = component
    }
  }
  ;(window as any)[CACHE_KEY] = cache
}

export function resolveIcon(name: string): any {
  if (!name) return null
  const cache = getCache()
  if (!cache) return null
  return cache[name] || null
}
