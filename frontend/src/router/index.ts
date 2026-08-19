/** Vue Router 路由配置 */
import { createRouter, createWebHistory } from 'vue-router'
import MapView from '@/views/MapView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'map', component: MapView },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

export default router
