/** API 客户端 — 与 FastAPI 网关通信 */
import axios from 'axios'
import type {
  RouteSearchRequest,
  RouteSearchResponse,
  TemplateInfo,
  GeoSceneStatus,
} from '@/types'
import { apiBaseUrl } from '@/config/config'

const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 180000, // 首次搜索含路网图构建，可能较慢
  headers: { 'Content-Type': 'application/json' },
})

export async function checkHealth(): Promise<{ status: string; version: string }> {
  const { data } = await apiClient.get('/health')
  return data
}

export async function getUserTemplates(): Promise<{ templates: TemplateInfo[] }> {
  const { data } = await apiClient.get('/user-templates')
  return data
}

export async function searchRoutes(req: RouteSearchRequest): Promise<RouteSearchResponse> {
  const { data } = await apiClient.post<RouteSearchResponse>('/routes/search', req)
  return data
}

export async function getGeoSceneStatus(): Promise<GeoSceneStatus> {
  const { data } = await apiClient.get('/geoscene/status')
  return data
}

export default apiClient
