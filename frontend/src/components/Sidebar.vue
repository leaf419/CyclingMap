<script setup lang="ts">
import { onMounted, computed } from 'vue'
import { useBikeFlowStore } from '@/stores/bikeflow'
import { useTheme } from '@/composables/useTheme'
import type { UserTemplate } from '@/types'

const store = useBikeFlowStore()
const { theme, toggle: toggleTheme } = useTheme()

const isSearching = computed(() => store.searchStatus === 'searching')
const canSearch = computed(() => !!store.source && !!store.target && !isSearching.value)

onMounted(() => {
  store.fetchTemplates()
})

function togglePickMode(mode: 'pick-source' | 'pick-target') {
  store.setInteractionMode(store.interactionMode === mode ? 'navigate' : mode)
}
</script>

<template>
  <div class="app-sidebar">
    <!-- Header -->
    <div class="sidebar-header">
      <div class="sidebar-logo">
        <div class="sidebar-logo-icon">🚲</div>
        <div class="sidebar-logo-text">
          <h1>BikeFlow</h1>
          <p>北京骑行路线智能分析系统</p>
        </div>
        <button class="theme-toggle" @click="toggleTheme" :title="theme === 'light' ? '切换暗色主题' : '切换亮色主题'">
          {{ theme === 'light' ? '🌙' : '☀️' }}
        </button>
        <button class="collapse-toggle" @click="store.toggleSidebar()" title="折叠侧边栏">
          <span class="collapse-icon">«</span>
        </button>
      </div>
    </div>

    <div class="sidebar-body">
      <!-- 起终点 -->
      <div class="sidebar-section">
        <div class="sidebar-section-title">路线设置</div>

        <label class="form-label">起点</label>
        <div class="coord-box" :class="{ empty: !store.source }">
          {{ store.source ? `${store.source[0].toFixed(6)}, ${store.source[1].toFixed(6)}` : '未设置' }}
        </div>
        <div style="display: flex; gap: 8px; margin-top: 6px">
          <button
            class="btn"
            :class="store.interactionMode === 'pick-source' ? 'btn-primary' : 'btn-ghost'"
            @click="togglePickMode('pick-source')"
          >
            {{ store.interactionMode === 'pick-source' ? '点选起点中…' : '选择起点' }}
          </button>
          <button class="btn btn-ghost" @click="store.setSource(null)" :disabled="!store.source">清除</button>
        </div>

        <label class="form-label" style="margin-top: 14px">终点</label>
        <div class="coord-box" :class="{ empty: !store.target }">
          {{ store.target ? `${store.target[0].toFixed(6)}, ${store.target[1].toFixed(6)}` : '未设置' }}
        </div>
        <div style="display: flex; gap: 8px; margin-top: 6px">
          <button
            class="btn"
            :class="store.interactionMode === 'pick-target' ? 'btn-primary' : 'btn-ghost'"
            @click="togglePickMode('pick-target')"
          >
            {{ store.interactionMode === 'pick-target' ? '点选终点中…' : '选择终点' }}
          </button>
          <button class="btn btn-ghost" @click="store.setTarget(null)" :disabled="!store.target">清除</button>
        </div>

        <div v-if="store.interactionMode === 'pick-source' || store.interactionMode === 'pick-target'" style="margin-top: 10px; font-size: 12px; color: var(--clr-info)">
          {{ store.interactionMode === 'pick-source' ? '请在地图上点击设置起点' : '请在地图上点击设置终点' }}
        </div>
      </div>

      <!-- 用户画像 -->
      <div class="sidebar-section">
        <div class="sidebar-section-title">骑行偏好</div>
        <label class="form-label">骑行者画像</label>
        <select
          class="form-select"
          :value="store.selectedTemplate"
          @change="store.setSelectedTemplate(($event.target as HTMLSelectElement).value as UserTemplate)"
          :disabled="store.templatesLoading"
        >
          <template v-if="store.templates.length > 0">
            <option v-for="t in store.templates" :key="t.key" :value="t.key">{{ t.name }} — {{ t.description }}</option>
          </template>
          <template v-else>
            <option value="commuter">通勤者 — 高效安全</option>
            <option value="tourist">游客 — 风景优先</option>
            <option value="fitness">健身者 — 长距离骑行</option>
            <option value="family">家庭 — 安全第一</option>
          </template>
        </select>
      </div>

      <!-- 搜索 -->
      <div class="sidebar-section">
        <button class="btn btn-primary" @click="store.executeSearch()" :disabled="!canSearch">
          {{ isSearching ? '正在分析路线...' : '开始搜索' }}
        </button>

        <div v-if="store.searchStatus === 'success'" style="margin-top: 10px; display: flex; align-items: center; justify-content: space-between">
          <div style="display: flex; align-items: center; gap: 8px">
            <span v-if="store.fromCache" class="cache-badge">缓存</span>
            <span v-if="store.pipelineDuration !== null" style="font-size: 11px; color: var(--clr-text-tertiary)">{{ store.pipelineDuration }}s</span>
          </div>
          <button class="btn btn-ghost" @click="store.resetSearch()">重置</button>
        </div>
      </div>

      <!-- 错误 -->
      <div v-if="store.errorMessage" class="status-error">{{ store.errorMessage }}</div>

      <!-- 搜索中 -->
      <div v-if="isSearching" class="sidebar-section">
        <div class="status-box">
          <div class="spinner" />
          <div class="status-text">正在分析路线</div>
          <div class="status-sub">数据加载 → 图构建 → 边权计算 → 路径搜索</div>
        </div>
      </div>
    </div>
  </div>
</template>
