# BikeFlow v3 — 北京骑行路线智能推荐系统

基于 GeoScene Enterprise GIS，采用 **ArcGIS Maps SDK for JavaScript（GeoScene 版 `@geoscene/core`）+ Vue3** 的北京骑行路线智能分析平台。

## 技术栈

| 层      | 技术                                          | 说明                                                    |
| ------ | ------------------------------------------- | ----------------------------------------------------- |
| 前端     | Vue3 + TypeScript + Vite + `@geoscene/core` | GeoScene Maps SDK，SceneView 3D 场景（建筑白模按 height\_m 拉伸） |
| 网关     | FastAPI + SQLAlchemy + SQLite               | 轻量 API 网关，集成 GeoScene Enterprise Server（比赛合规核心）       |
| 算法     | Python（NetworkX / Shapely / GeoPandas）      | 纯算法引擎，零 Web 依赖                                        |
| GIS 服务 | GeoScene Enterprise Server                  | 服务器端 GIS 核心（3 个 MapServer）                            |
| 数据     | newdata（GeoJSON）+ File Geodatabase          | 官方最新数据，SQLite 缓存                                      |

## 架构

```
frontend/   Vue3 + @geoscene/core（SceneView 3D）
   │  HTTP /api（经 Vite 代理或 nginx 反代）
   ▼
gateway/    FastAPI 网关 + GeoScene Enterprise Server 集成（/api/geoscene/*）
   │  调用算法层   │  /data 静态挂载 newdata
   ▼
algorithm/  纯算法引擎：数据加载 → 路网图构建 → 路径搜索 → 建筑避让检测
   │
newdata/    官方最新数据（segments 66,220 / buildings 67,587 / stations 3,293）
```

## 数据规模（newdata）

| 数据           | 规模               | 说明                                               |
| ------------ | ---------------- | ------------------------------------------------ |
| 街道段 segments | 66,220 段         | 含预计算四维边权（safety/comfort/scenery/cost\_composite） |
| 建筑 buildings | 67,587 栋         | Polygon + height\_m（3D 白模拉伸）                     |
| 停车点 stations | 3,293 个          | 共享单车停车位                                          |
| 路线点属性        | 23,121 行 × 190 列 | 官方地图匹配后的路线点级属性（含 edge 拓扑）                        |

## 核心功能

1. **四维边权模型**：安全 / 舒适 / 风景 / 综合成本加权融合为综合骑行成本
2. **多变体路径搜索**：Dijkstra 多变体（通勤/游客/健身/家庭四种画像）
3. **穿楼避让**：路网图按子段存储精确几何 + 建筑相交检测，路线不穿楼
4. **连线去折返**：路线展开按方向对齐，杜绝坐标链折返与跳线
5. **3D 场景**：GeoScene SceneView，建筑白模拉伸 + 路线管线叠加

## 快速开始

```bash
# 1) 启动网关（:8000，自动挂载 newdata 到 /data）
uvicorn gateway.app:app --port 8000

# 2) 启动前端（:5173，/api 与 /data 已代理到网关）
cd frontend && npm install && npm run dev
```

首次搜索会构建路网图（约 30s），之后命中磁盘缓存（`database/processed/nx_graph.pkl`）与 SQLite 路由缓存，秒级响应。

## 路线推荐

| 画像          | 策略                     | 路线数 |
| ----------- | ---------------------- | --- |
| commuter 通勤 | cost\_composite / 距离最短 | 2   |
| tourist 游客  | 风景优先多档绕行               | 5   |
| fitness 健身  | 长距离舒适/风景               | 5   |
| family 家庭   | 安全优先                   | 4   |

## GeoScene 服务发布

发布 3 个 MapServer（街道段/停车点/建筑）到 GeoScene Enterprise Server：

```powershell
# 方式 A：GeoScene Pro 环境（arcpy）
python tools/geoscene/publish_with_arcpy.py --publish

# 方式 B：虚拟机一键部署
deploy\deploy_geoscene_server.ps1 -ServerUrl https://<IP>:6443/arcgis -ServerUser siteadmin -ServerPassword xxx

# 检查服务状态
python tools/geoscene/publish_services.py --check
```

服务清单（发布在 `北京市骑行地图基础数据` 文件夹下）：`BikeSegments_MapService`、`BikeStations_MapService`、`BikeBuildings_MapService`（完整 REST 地址见 `docs/部署文档.md`）。

> **GeoScene 地址三层统一配置**：Server URL/Token/服务名经 `.env` 的 `BIKEFLOW_GEOSCENE_*` 注入，
> 后端与算法层直接读取；前端经网关 `/api/geoscene/proxy` 代理加载，数据源模式由 `VITE_DATA_SOURCE`（`local`/`geoscene`）切换。

## 测试

```bash
python -m pytest algorithm/tests gateway/tests database/tests -q   # 后端
cd frontend && npm run build                                       # 前端 TypeScript 零错误构建
```

## 比赛合规（GeoScene 杯 C 组）

- **服务器端 GIS 核心基于 GeoScene Enterprise Server**（`gateway/service/geoscene_client.py` + 3 个 MapServer）
- 前端采用 GeoScene Maps SDK for JavaScript（`@geoscene/core`，ArcGIS Maps SDK 同源）
- 底图：天地图数据（token 经环境变量注入）
- 数据存储：File Geodatabase + SQLite（比赛推荐格式）
- Algorithm 层零 Web 依赖，开源技术（NetworkX / Shapely）

***

> 详细架构与算法见 [`docs/README.md`](docs/README.md) 与 [`docs/algorithms.md`](docs/algorithms.md)。

