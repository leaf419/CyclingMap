<script setup lang="ts">
import { useBikeFlowStore } from '@/stores/bikeflow'
import { ROUTE_COLORS, METRIC_COLORS } from '@/config/colors'

const store = useBikeFlowStore()
</script>

<template>
  <div v-if="store.routes.length > 0" class="route-panel">
    <div class="route-panel-title">
      <span>Pareto 最优路线</span>
      <span class="route-panel-count">{{ store.routes.length }} 条</span>
    </div>

    <div class="route-list">
      <div
        v-for="(route, idx) in store.routes"
        :key="route.route_id"
        class="route-item"
        :class="{ selected: route.route_id === store.selectedRouteId, best: route.route_id === store.bestRouteId }"
        @click="store.setSelectedRouteId(route.route_id)"
      >
        <div class="route-item-header">
          <div class="route-item-left">
            <div class="route-color-dot" :style="{ background: ROUTE_COLORS[idx % ROUTE_COLORS.length] }" />
            <span class="route-name">路线 #{{ route.route_id + 1 }}</span>
            <span v-if="route.route_id === store.bestRouteId" class="route-badge">推荐</span>
          </div>
          <span class="route-rank">#{{ idx + 1 }}</span>
        </div>

        <div class="route-meta">
          <span class="route-meta-item">
            <span class="route-meta-dot" :style="{ background: METRIC_COLORS[0] }" />
            {{ (route.metrics.total_length / 1000).toFixed(1) }}km
          </span>
          <span class="route-meta-item">
            <span class="route-meta-dot" :style="{ background: METRIC_COLORS[1] }" />
            安全{{ (route.metrics.avg_safety * 100).toFixed(0) }}%
          </span>
          <span class="route-meta-item">
            <span class="route-meta-dot" :style="{ background: METRIC_COLORS[2] }" />
            风景{{ (route.metrics.avg_scenery * 100).toFixed(0) }}%
          </span>
        </div>
      </div>
    </div>
  </div>
</template>
