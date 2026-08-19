# BikeFlow v3 — 北京骑行路线智能分析系统

## 系统概述

BikeFlow v3 是基于 GeoScene Enterprise 的北京骑行路线智能分析系统。系统融合街景指标、海量 POI 与 3,293 个共享单车停车点数据，基于预计算四维边权（安全性/舒适度/风景/综合体验）与 Dijkstra 多变体路径搜索，生成 Pareto 最优骑行路线推荐。前端基于 ArcGIS Maps SDK for JavaScript（GeoScene 版 `@geoscene/core`）+ Vue3，采用 SceneView 三维场景渲染建筑白模与路线管线。

## 目录结构

```
BikeFlow/
├── frontend/       # Vue3 + @geoscene/core 前端（SceneView 3D 场景）
│   └── src/
│       ├── views/       # MapView.vue（GeoScene SceneView 初始化与图层管理）
│       ├── components/  # Sidebar / RouteCompare / MetricsPanel
│       ├── stores/      # Pinia 状态管理
│       ├── api/         # 网关 API 客户端
│       └── types/       # TypeScript 类型定义
├── gateway/        # FastAPI 网关 + GeoScene Enterprise Server 集成
│   ├── app.py          # 应用入口（/data 静态挂载 newdata）
│   ├── api/            # REST 路由（health/geoscene/user-templates/routes）
│   ├── service/        # route_service + geoscene_client（GIS 能力代理）
│   └── db/             # SQLAlchemy 缓存模型（SQLite）
├── algorithm/      # 纯算法引擎（零 Web 依赖）
│   ├── data/           # 数据加载器（newdata 优先，database 回退）
│   ├── graph/          # 指标传播（旧版异构图构建，主流程不依赖）
│   ├── weights/        # 四维边权模型
│   ├── routing/        # 路径搜索（direct_search / nsga2）+ 建筑避让检测
│   └── pipeline.py     # 管道编排（含 nx 图缓存）
├── newdata/        # 官方最新数据（segments/buildings/stations/routes/路线点属性）
├── database/       # SQLite 数据库 + repository 统一访问层
├── rendering/      # 渲染数据导出（GeoJSON + 路线展开 overlay）
├── tools/          # 爬虫 + GeoScene 服务发布脚本
├── deploy/         # 部署脚本（网关/前端/GeoScene 服务发布）
└── docs/           # 文档
```

数据流：`newdata/`（GeoJSON）→ `algorithm/`（路网图构建 + 路径搜索）→ `gateway/`（FastAPI 网关，GeoScene Server 集成）→ `frontend/`（GeoScene SceneView 3D 渲染）。

## 快速开始

```bash
# 1) 网关（在项目根目录运行）
pip install -r gateway/requirements.txt
uvicorn gateway.app:app --reload --port 8000

# 2) 前端
cd frontend
npm install
npm run dev

# 3) GeoScene 服务发布（需 GeoScene Enterprise Server / Pro）
python tools/geoscene/publish_with_arcpy.py --publish
```

## 数据层

- **newdata/**：官方最新数据，算法层优先加载
  - `segments.geojson`（66,220 段，含预计算边权）
  - `buildings.geojson`（67,587 栋，含 height_m）
  - `stations.geojson`（3,293 个停车点）
  - `complete_route_point_attributes.csv`（23,121 行 × 190 列，官方地图匹配后的路线点属性）
- **database/**：SQLite 空间库（bikeflow.sqlite）+ repository 统一只读访问层
- **缓存**：`database/processed/nx_graph.pkl`（路网图缓存）、`database/cache/bikeflow.db`（路由结果缓存）
- **GeoScene 服务配置**：Server URL/Token/服务名经 `.env` 的 `BIKEFLOW_GEOSCENE_*` 统一注入（`algorithm/config.py` 与 `gateway/core/config.py` 均读取）；前端经网关 `/api/geoscene/proxy` 代理加载，数据源模式由 `VITE_DATA_SOURCE`（`local`/`geoscene`）切换

## 核心算法

详见 [`docs/algorithms.md`](algorithms.md)：

1. 四维边权模型（安全/舒适/风景/综合成本）
2. Dijkstra 多变体路径搜索（四种用户画像）
3. **穿楼避让**：路网图按子段存储精确几何（`build_nx_graph`），路线展开按方向对齐（`expand_route_to_coords`），叠加建筑相交检测
4. **连线去折返**：边级几何 + 方向对齐，杜绝坐标链折返与跳线

## 比赛合规（GeoScene 杯 C 组 GIS 应用开发组）

- **服务器端 GIS 核心基于 GeoScene Enterprise Server**：网关层 `geoscene_client` 负责探测与代理 3 个 MapServer；GeoScene 不可达时回退本地 `/data` 静态数据（开发模式）
- **前端**：采用 GeoScene Maps SDK for JavaScript（`@geoscene/core`），符合比赛 Web API 要求
- **底图**：天地图数据（`tools/crawlers/download_tianditu_tiles.py`）
- **数据存储**：File Geodatabase（`tools/geoscene/data/`）+ SQLite（真实数据库系统）
- **数据源**：中国境内数据（北京六区），无境外数据
- **Algorithm 层**：开源技术（NetworkX / Shapely），零 Web 依赖

## 运行环境

- Python 3.11+（开发机实测 3.13）、Node.js 20+
- GeoScene Enterprise Server（比赛组委会提供，可选：本地开发自动回退）
- Windows 10/11 或 Linux

## 测试

```bash
python -m pytest database/tests algorithm/tests gateway/tests -q    # 后端
cd frontend && npm run build                                        # 前端 TypeScript 零错误构建
```
