/** 主题切换（light/dark） */
import { ref, watch } from 'vue'

type Theme = 'light' | 'dark'

const STORAGE_KEY = 'theme'

function isTheme(value: string | null): value is Theme {
  return value === 'light' || value === 'dark'
}

function readStoredTheme(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY)
  } catch {
    return null
  }
}

function persistTheme(value: Theme) {
  try {
    localStorage.setItem(STORAGE_KEY, value)
  } catch {
    /* 隐私模式或存储受限时忽略，主题仍会生效于本次会话 */
  }
}

function getInitialTheme(): Theme {
  // 优先读取用户已保存的选择；无效值时回退系统偏好
  const stored = readStoredTheme()
  if (isTheme(stored)) return stored
  if (typeof window.matchMedia === 'function'
      && window.matchMedia('(prefers-color-scheme: dark)').matches) {
    return 'dark'
  }
  return 'light'
}

const theme = ref<Theme>(getInitialTheme())

// ── GeoScene 地图控件主题 CSS 动态切换 ──
// main.ts 已静态引入 light 主题；暗色主题体积较大（约 350KB），
// 仅在需要时按需加载，并在切回亮色时卸载，避免常驻内存。
let darkThemeNodes: Element[] | null = null

async function applyGeosceneTheme(t: Theme) {
  if (t === 'dark') {
    if (darkThemeNodes) return
    const before = new Set(
      Array.from(document.head.querySelectorAll('style, link[rel="stylesheet"]')),
    )
    await import('@geoscene/core/assets/geoscene/themes/dark/main.css')
    const after = Array.from(
      document.head.querySelectorAll('style, link[rel="stylesheet"]'),
    )
    darkThemeNodes = after.filter((node) => !before.has(node))
  } else if (darkThemeNodes) {
    darkThemeNodes.forEach((node) => node.remove())
    darkThemeNodes = null
  }
}

watch(
  theme,
  (value) => {
    document.documentElement.setAttribute('data-theme', value)
    persistTheme(value)
    applyGeosceneTheme(value)
  },
  { immediate: true },
)

export function useTheme() {
  const toggle = () => {
    theme.value = theme.value === 'light' ? 'dark' : 'light'
  }
  return { theme, toggle }
}
