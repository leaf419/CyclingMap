/**
 * 前端数据接口统一配置
 *
 * 集中管理前端所有数据调用地址，便于在「本地数据」与
 * 「GeoScene Server 服务」之间切换。默认接入本地数据：
 *  - API 网关基地址（经 vite proxy 转发到后端 :8000）
 *  - 地图图层数据源（经网关 /data 静态挂载 newdata 目录）
 *  - GeoScene 服务数据源（预留：经网关 /api/geoscene/proxy 代理加载，GeoScene 不可达时网关返回 503）
 */

/** 后端 API 网关基地址（本地开发经 vite proxy 转发到 :8000） */
export const apiBaseUrl = '/api'

/**
 * GeoScene Enterprise Server 网关代理基地址（预留数据接口）
 * 网关 /api/geoscene/proxy/{service}/{path} 反向代理已发布的 MapServer，
 * 规避跨域与内网端口暴露；对应 gateway/service/geoscene_client.py 的 SERVICE_NAMES。
 */
export const geosceneProxyBase = `${apiBaseUrl}/geoscene/proxy`

export interface MapLayerSources {
  /** 建筑白模（按 height_m 字段拉伸） */
  buildings: string
  /** 骑行路网 */
  segments: string
  /** 行政区划边界 */
  districts: string
}

/** 本地数据源（默认）：经网关 /data 静态挂载读取 newdata 目录 */
const localSource: MapLayerSources = {
  buildings: '/data/buildings.geojson',
  segments: '/data/segments.geojson',
  districts: '/data/beijing_districts_osm.geojson',
}

/**
 * GeoScene 服务数据源（预留）：经网关代理加载已发布服务（MapServer export 返回 GeoJSON）
 * 注意：MapServer export 受 maxRecordCount（默认 10000）限制，全量路网建议改用
 *       FeatureLayer 直接加载 MapServer 服务 URL（GeoScene JS API 原生支持动态分块）。
 */
export const geosceneSource: MapLayerSources = {
  buildings: `${geosceneProxyBase}/buildings/export?f=geojson&where=1%3D1&outSR=4326`,
  segments: `${geosceneProxyBase}/segments/export?f=geojson&where=1%3D1&outSR=4326`,
  // 行政区划边界未发布为 MapServer，保持本地数据源
  districts: '/data/beijing_districts_osm.geojson',
}

/** 数据源模式：'local' 加载本地 /data 静态数据；'geoscene' 经网关代理加载 GeoScene 服务 */
export type DataSourceMode = 'local' | 'geoscene'

/**
 * 当前数据源模式（可通过构建环境变量 VITE_DATA_SOURCE 覆盖，如 .env 中设置
 * VITE_DATA_SOURCE=geoscene；默认 local）
 */
export const dataSourceMode: DataSourceMode =
  (import.meta.env.VITE_DATA_SOURCE as DataSourceMode | undefined) ?? 'local'

/** 当前启用的图层数据源（按 dataSourceMode 自动选择） */
export const dataSource: MapLayerSources =
  dataSourceMode === 'geoscene' ? geosceneSource : localSource
