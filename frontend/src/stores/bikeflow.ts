/** Pinia 全局状态管理 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import type {
  LatLng,
  RouteResult,
  SearchStatus,
  TemplateInfo,
  UserTemplate,
  InteractionMode,
} from '@/types'
import { searchRoutes, getUserTemplates } from '@/api'

export const useBikeFlowStore = defineStore('bikeflow', () => {
  // ── 搜索状态 ──
  const searchStatus = ref<SearchStatus>('idle')
  const errorMessage = ref<string | null>(null)

  // ── 搜索输入 ──
  const source = ref<LatLng | null>(null)
  const target = ref<LatLng | null>(null)
  const selectedTemplate = ref<UserTemplate>('commuter')

  // ── 搜索结果 ──
  const routes = ref<RouteResult[]>([])
  const bestRouteId = ref<number | null>(null)
  const selectedRouteId = ref<number | null>(null)
  const fromCache = ref(false)
  const pipelineDuration = ref<number | null>(null)

  // ── 用户模板 ──
  const templates = ref<TemplateInfo[]>([])
  const templatesLoading = ref(false)

  // ── 地图状态 ──
  const mapCenter = ref<[number, number]>([116.4, 39.92])
  const interactionMode = ref<InteractionMode>('navigate')
  const sidebarCollapsed = ref(false)

  // ── Actions ──
  function setSource(coords: LatLng | null) {
    source.value = coords
  }
  function setTarget(coords: LatLng | null) {
    target.value = coords
  }
  function setSelectedTemplate(t: UserTemplate) {
    selectedTemplate.value = t
  }
  function setSelectedRouteId(id: number | null) {
    selectedRouteId.value = id
  }
  function setMapCenter(center: [number, number]) {
    mapCenter.value = center
  }
  function setInteractionMode(mode: InteractionMode) {
    interactionMode.value = mode
  }
  function toggleSidebar() {
    sidebarCollapsed.value = !sidebarCollapsed.value
  }

  async function fetchTemplates() {
    templatesLoading.value = true
    try {
      const resp = await getUserTemplates()
      templates.value = resp.templates
    } catch {
      /* ignore */
    } finally {
      templatesLoading.value = false
    }
  }

  async function executeSearch() {
    if (!source.value || !target.value) {
      errorMessage.value = '请先设置起点和终点'
      return
    }
    searchStatus.value = 'searching'
    errorMessage.value = null
    try {
      const resp = await searchRoutes({
        source: source.value,
        target: target.value,
        user_template: selectedTemplate.value,
      })
      if (!resp.routes || resp.routes.length === 0) {
        searchStatus.value = 'error'
        errorMessage.value = '起终点之间未找到可行路线，请更换起终点位置'
        routes.value = []
        bestRouteId.value = null
        selectedRouteId.value = null
        return
      }
      searchStatus.value = 'success'
      routes.value = resp.routes
      bestRouteId.value = resp.best_route_id
      selectedRouteId.value = resp.best_route_id
      fromCache.value = resp.from_cache
      pipelineDuration.value = resp.pipeline_duration_sec ?? null
      if (resp.scene_config?.center) {
        mapCenter.value = resp.scene_config.center as [number, number]
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '搜索失败'
      searchStatus.value = 'error'
      errorMessage.value = msg
    }
  }

  function resetSearch() {
    searchStatus.value = 'idle'
    errorMessage.value = null
    routes.value = []
    bestRouteId.value = null
    selectedRouteId.value = null
    fromCache.value = false
    pipelineDuration.value = null
  }

  return {
    searchStatus,
    errorMessage,
    source,
    target,
    selectedTemplate,
    routes,
    bestRouteId,
    selectedRouteId,
    fromCache,
    pipelineDuration,
    templates,
    templatesLoading,
    mapCenter,
    interactionMode,
    sidebarCollapsed,
    setSource,
    setTarget,
    setSelectedTemplate,
    setSelectedRouteId,
    setMapCenter,
    setInteractionMode,
    toggleSidebar,
    fetchTemplates,
    executeSearch,
    resetSearch,
  }
})
