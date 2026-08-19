<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, watch, nextTick } from 'vue'
import Map from '@geoscene/core/Map'
import SceneView from '@geoscene/core/views/SceneView'
import GeoJSONLayer from '@geoscene/core/layers/GeoJSONLayer'
import GraphicsLayer from '@geoscene/core/layers/GraphicsLayer'
import Graphic from '@geoscene/core/Graphic'
import Point from '@geoscene/core/geometry/Point'
import Polyline from '@geoscene/core/geometry/Polyline'
import ExtrudeSymbol3DLayer from '@geoscene/core/symbols/ExtrudeSymbol3DLayer'
import PolygonSymbol3D from '@geoscene/core/symbols/PolygonSymbol3D'
import LineSymbol3D from '@geoscene/core/symbols/LineSymbol3D'
import LineSymbol3DLayer from '@geoscene/core/symbols/LineSymbol3DLayer'
import SimpleMarkerSymbol from '@geoscene/core/symbols/SimpleMarkerSymbol'
import SimpleLineSymbol from '@geoscene/core/symbols/SimpleLineSymbol'
import { useBikeFlowStore } from '@/stores/bikeflow'
import { useTheme } from '@/composables/useTheme'
import { dataSource } from '@/config/config'
import { ROUTE_COLORS } from '@/config/colors'
import Sidebar from '@/components/Sidebar.vue'
import RouteCompare from '@/components/RouteCompare.vue'
import MetricsPanel from '@/components/MetricsPanel.vue'
import type { LatLng } from '@/types'

const store = useBikeFlowStore()
const { theme } = useTheme()
const viewRef = ref<HTMLDivElement | null>(null)

let map: Map | null = null
let view: SceneView | null = null
let routeLayer: GraphicsLayer | null = null
let markerLayer: GraphicsLayer | null = null
let resizeObserver: ResizeObserver | null = null

/** 根据当前主题返回底图样式（亮色浅灰 / 暗色深灰） */
function basemapForTheme(): string {
  return theme.value === 'dark' ? 'dark-gray-vector' : 'gray-vector'
}

// SceneView 运行时存在 resize()，类型声明未暴露，用断言调用
function resizeView() {
  ;(view as unknown as { resize?: () => void })?.resize?.()
}

function buildBuildingsLayer(): GeoJSONLayer {
  // 建筑白模：按 height_m 字段拉伸
  return new GeoJSONLayer({
    url: dataSource.buildings,
    title: '建筑白模',
    renderer: {
      type: 'simple',
      symbol: new PolygonSymbol3D({
        symbolLayers: [
          new ExtrudeSymbol3DLayer({
            material: { color: [190, 214, 240, 0.9] },
          }),
        ],
      }),
      visualVariables: [
        {
          type: 'size',
          field: 'height_m',
          valueUnit: 'meters',
        } as never,
      ],
    } as never,
  })
}

function buildRoadsLayer(): GeoJSONLayer {
  return new GeoJSONLayer({
    url: dataSource.segments,
    title: '路网',
    renderer: {
      type: 'simple',
      symbol: new LineSymbol3D({
        symbolLayers: [
          new LineSymbol3DLayer({
            size: 1.5,
            material: { color: [102,205,170, 0.7] },
          }),
        ],
      }),
    } as never,
  })
}

function buildDistrictsLayer(): GeoJSONLayer {
  // 北京市 16 区行政区边界
  return new GeoJSONLayer({
    url: dataSource.districts,
    title: '北京市政区',
    renderer: {
      type: 'simple',
      symbol: new LineSymbol3D({
        symbolLayers: [
          new LineSymbol3DLayer({
            size: 1,
            material: { color: [90, 110, 130, 0.5] },
          }),
        ],
      }),
    } as never,
  })
}

onMounted(() => {
  if (!viewRef.value) return

  map = new Map({
    basemap: basemapForTheme(),
  })

  view = new SceneView({
    container: viewRef.value,
    map,
    center: store.mapCenter,
    zoom: 10,
    viewingMode: 'global',
  })

  const districtsLayer = buildDistrictsLayer()
  const buildingsLayer = buildBuildingsLayer()
  const roadsLayer = buildRoadsLayer()
  routeLayer = new GraphicsLayer()
  markerLayer = new GraphicsLayer()

  map.addMany([districtsLayer, roadsLayer, buildingsLayer, routeLayer, markerLayer])

  view.on('click', (event) => {
    const mapPoint = event.mapPoint as unknown as { longitude: number; latitude: number }
    if (!mapPoint) return
    const coords: LatLng = [mapPoint.longitude, mapPoint.latitude]
    if (store.interactionMode === 'pick-source') {
      store.setSource(coords)
      store.setInteractionMode('navigate')
    } else if (store.interactionMode === 'pick-target') {
      store.setTarget(coords)
      store.setInteractionMode('navigate')
    }
  })

  view.when(() => {
    renderMarkers()
    renderRoutes()
    // 设置初始俯仰角，让 3D 建筑白模的高度比例可见
    view?.goTo({ tilt: 55 }).catch(() => undefined)
    // 将左上角默认控件（指南针/缩放/导航切换/版权）移到右下角
    ;[ 'zoom', 'navigation-toggle','compass'].forEach((id) => {
      try {
        view?.ui.move(id, 'top-right')
      } catch {
        /* 组件可能不存在，忽略 */
      }
    })
    // 确保初始尺寸正确（容器可能因 flex 布局时序尚未铺满）
    resizeView()
  })

  // 监听容器尺寸变化，保证地图始终自适应铺满
  if (typeof ResizeObserver !== 'undefined' && viewRef.value) {
    resizeObserver = new ResizeObserver(() => resizeView())
    resizeObserver.observe(viewRef.value)
  }

  // 窗口尺寸变化时同步重算
  window.addEventListener('resize', resizeView)

  // 布局稳定后再次 resize，兜底解决 canvas 只占部分宽度的问题
  nextTick(() => resizeView())
  setTimeout(resizeView, 100)
  setTimeout(resizeView, 500)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeView)
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  if (view) {
    view.destroy()
    view = null
  }
  map = null
})

// 地图中心变化时平移
watch(() => store.mapCenter, (center) => {
  if (view) {
    view.goTo({ center, zoom: 10 }).catch(() => undefined)
  }
})

// 主题切换时同步底图样式，保证夜间模式整体一致
watch(theme, () => {
  if (map) {
    map.basemap = basemapForTheme()
  }
})

function renderMarkers() {
  if (!markerLayer) return
  markerLayer.removeAll()

  if (store.source) {
    markerLayer.add(new Graphic({
      geometry: new Point({ longitude: store.source[0], latitude: store.source[1] }),
      symbol: new SimpleMarkerSymbol({
        style: 'circle',
        color: '#27ae60',
        size: 14,
        outline: new SimpleLineSymbol({ style: 'solid', color: '#ffffff', width: 2 }),
      }),
      attributes: { type: 'source' },
    }))
  }
  if (store.target) {
    markerLayer.add(new Graphic({
      geometry: new Point({ longitude: store.target[0], latitude: store.target[1] }),
      symbol: new SimpleMarkerSymbol({
        style: 'circle',
        color: '#e74c3c',
        size: 14,
        outline: new SimpleLineSymbol({ style: 'solid', color: '#ffffff', width: 2 }),
      }),
      attributes: { type: 'target' },
    }))
  }
}

function renderRoutes() {
  const layer = routeLayer
  if (!layer) return
  layer.removeAll()

  store.routes.forEach((route, idx) => {
    if (route.coordinates.length < 2) return
    const isSelected = route.route_id === store.selectedRouteId
    const isBest = route.route_id === store.bestRouteId
    const color = ROUTE_COLORS[idx % ROUTE_COLORS.length]
    const size = isBest ? 8 : isSelected ? 6 : 4

    const polyline = new Polyline({
      paths: [route.coordinates.map((c) => [c[0], c[1]])],
      spatialReference: { wkid: 4326 },
    })

    layer.add(new Graphic({
      geometry: polyline,
      symbol: new LineSymbol3D({
        symbolLayers: [
          new LineSymbol3DLayer({
            size,
            material: { color: hexToRgb(color, isSelected ? 1 : isBest ? 0.9 : 0.6) },
          }),
        ],
      }),
      attributes: { routeId: route.route_id },
    }))
  })
}

function hexToRgb(hex: string, alpha: number): number[] {
  const h = hex.replace('#', '')
  const r = parseInt(h.substring(0, 2), 16)
  const g = parseInt(h.substring(2, 4), 16)
  const b = parseInt(h.substring(4, 6), 16)
  return [r, g, b, alpha]
}

watch(() => store.source, renderMarkers)
watch(() => store.target, renderMarkers)
watch(
  () => [store.routes, store.selectedRouteId, store.bestRouteId],
  renderRoutes,
  { deep: true },
)
watch(() => store.sidebarCollapsed, () => {
  // 侧边栏折叠/展开后，待过渡结束重新计算地图容器尺寸
  setTimeout(resizeView, 350)
})
</script>

<template>
  <div class="app-layout">
    <Sidebar :class="{ collapsed: store.sidebarCollapsed }" />
    <div class="app-main">
      <div ref="viewRef" class="map-container" />
      <div class="map-watermark">BikeFlow v3 · 北京主城区 · 骑行路线智能分析 · GeoScene SceneView</div>
      <RouteCompare />
      <MetricsPanel />
      <button
        v-if="store.sidebarCollapsed"
        class="sidebar-expand-btn"
        @click="store.toggleSidebar()"
        title="展开侧边栏"
      >
        »
      </button>
      <div
        v-if="store.interactionMode !== 'navigate'"
        class="map-hint"
      >
        {{ store.interactionMode === 'pick-source' ? '在地图上点击设置起点 (A)' : '在地图上点击设置终点 (B)' }}
      </div>
    </div>
  </div>
</template>
