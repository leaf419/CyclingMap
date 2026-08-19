<script setup lang="ts">
import { computed } from 'vue'
import { useBikeFlowStore } from '@/stores/bikeflow'
import type { RouteMetrics } from '@/types'

const store = useBikeFlowStore()

const selected = computed(() => {
  if (store.routes.length === 0) return null
  return store.routes.find((r) => r.route_id === store.selectedRouteId)
    || store.routes.find((r) => r.route_id === store.bestRouteId)
    || null
})

interface MetricDef {
  key: keyof RouteMetrics
  label: string
  max: number
  color: string
  suffix?: string
  transform?: (v: number) => number
}

const METRICS: MetricDef[] = [
  { key: 'total_length', label: '总距离', max: 20, color: '#3B82F6', suffix: ' km', transform: (v) => v / 1000 },
  { key: 'avg_safety', label: '安全性', max: 1, color: '#10B981' },
  { key: 'avg_comfort', label: '舒适度', max: 1, color: '#34D399' },
  { key: 'avg_scenery', label: '风景指数', max: 1, color: '#F59E0B' },
  { key: 'avg_traffic_stress', label: '交通压力', max: 1, color: '#F97316' },
  { key: 'avg_beauty', label: '美观度', max: 1, color: '#8B5CF6' },
  { key: 'avg_pref_score', label: '偏好得分', max: 1, color: '#06B6D4' },
  { key: 'num_segments', label: '街道段数', max: 60, color: '#6B7280' },
]

function displayValue(m: RouteMetrics, def: MetricDef): string {
  const v = def.transform ? def.transform(m[def.key]) : m[def.key]
  const n = def.suffix ? 2 : 0
  return v.toFixed(n) + (def.suffix || '')
}

function pct(m: RouteMetrics, def: MetricDef): number {
  const v = def.transform ? def.transform(m[def.key]) : m[def.key]
  return Math.min((v / def.max) * 100, 100)
}
</script>

<template>
  <div v-if="selected" class="metrics-panel">
    <div class="metrics-header">
      <span class="metrics-title">路线 #{{ selected.route_id + 1 }} 详情</span>
      <span v-if="selected.route_id === store.bestRouteId" class="route-badge">推荐</span>
    </div>

    <div class="metrics-grid">
      <div v-for="def in METRICS" :key="def.key" class="metric-card">
        <div class="metric-label">{{ def.label }}</div>
        <div class="metric-value">{{ displayValue(selected.metrics, def) }}</div>
        <div class="metric-bar">
          <div class="metric-bar-fill" :style="{ width: pct(selected.metrics, def) + '%', background: def.color }" />
        </div>
      </div>
    </div>

    <div class="segments-count">
      {{ selected.metrics.num_segments }} 个街道段 ·
      <span :style="{ color: selected.metrics.building_intersections === 0 ? 'var(--clr-accent)' : 'var(--clr-danger)' }">
        {{ selected.metrics.building_intersections === 0 ? '' : `` }}
      </span>
    </div>
  </div>
</template>
