/** BikeFlow 前端类型定义 */

export type LatLng = [number, number]

export interface RouteMetrics {
  total_length: number
  total_cost: number
  avg_safety: number
  avg_comfort: number
  avg_scenery: number
  avg_traffic_stress: number
  avg_beauty: number
  avg_pref_score: number
  num_segments: number
  building_intersections: number
}

export interface RouteResult {
  route_id: number
  coordinates: LatLng[]
  metrics: RouteMetrics
}

export interface SceneConfig {
  center: [number, number]
  zoom?: number
  template?: string
}

export interface RouteSearchResponse {
  routes: RouteResult[]
  best_route_id: number
  scene_config: SceneConfig
  from_cache: boolean
  pipeline_duration_sec?: number
}

export interface RouteSearchRequest {
  source: LatLng
  target: LatLng
  user_template: UserTemplate
  use_cache?: boolean
}

export type UserTemplate = 'commuter' | 'tourist' | 'fitness' | 'family'

export interface TemplateInfo {
  key: UserTemplate
  name: string
  description: string
}

export type SearchStatus = 'idle' | 'searching' | 'success' | 'error'

export type InteractionMode = 'navigate' | 'pick-source' | 'pick-target'

export interface GeoSceneStatus {
  available: boolean
  server_url?: string
  services?: Record<string, unknown>
}
