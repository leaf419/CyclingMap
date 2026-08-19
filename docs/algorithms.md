# 算法说明

## 概述

BikeFlow v3 的路径推荐算法分为三层：**数据接入**（newdata 预计算边权）、**路径搜索**（Dijkstra 多变体 / NSGA-II）、**路线后处理**（穿楼避让 + 连线去折返）。核心路网为 66,220 段街道段，首次构建路网图约 30s，之后命中磁盘缓存秒级响应。

## 1. 数据接入（newdata）

最新数据 `newdata/segments.geojson` 已含预计算四维边权，算法层直接加载构建路网图，**跳过街景指标传播与边权计算的 stage1/2/3**：

| 数据 | 规模 | 字段 |
|---|---|---|
| segments | 66,220 段 | `seg_id` `length` `cost_composite` `w_safety` `w_comfort` `w_scenery` `f_traffic_stress` `v_beauty` `v_greenery` |
| buildings | 67,587 栋 | `place_id` `height_m` `area_m2` |
| stations | 3,293 个 | `station_id` `name` `capacity` |

## 2. 路网图构建（`build_nx_graph`）

从 segment GeoDataFrame 构建 NetworkX 图，做标准路网拓扑清理：

1. **端点吸附**：距离 < 15m 的端点合并为同一路口节点（解决浮点偏差）
2. **路段拆分**：支路端点投影到主干道内部时，在该点拆分路段（解决 T 型路口）
3. **子段几何存储**：每条边用 `shapely.ops.substring` 截取子段精确几何，存入 `edge["coords"]`（**穿楼/连线反复修复的关键**）

图规模：约 62,930 节点、90,979 边（66,220 段拆分后）。

## 3. 四维边权模型

每条街道段 `e` 有四维指标，加权融合为综合骑行成本：

```
cost_composite(e) = length × (1 − (α·w_safety + β·w_comfort + γ·w_scenery + δ·w_experience))
```

| 维度 | 边属性 | 含义 |
|---|---|---|
| 安全性 | `w_safety` | 骑行道类型、物理隔离、机动车压力等 8 项加权 |
| 舒适度 | `w_comfort` | 路面质量、坑洼、障碍、骑行宽度等 10 项加权 |
| 风景 | `w_scenery` | 绿视率、树荫、开阔度、水景、美观度等 12 项加权 |
| 综合成本 | `cost_composite` | 四维加权融合（0.30/0.25/0.25/0.20），越低越好 |

newdata 已预计算上述权重，算法层直接使用。

> GeoScene 服务地址（数据回退来源）：`basemap_loader` 从 GeoScene MapServer 下载底图数据时，
> Server URL/Token/服务名经环境变量 `BIKEFLOW_GEOSCENE_SERVER_URL` / `BIKEFLOW_GEOSCENE_SERVER_TOKEN` /
> `BIKEFLOW_GEOSCENE_SERVICE_*` 注入（`algorithm/config.py`，默认 `https://localhost:6443/arcgis`）。

## 4. 画像定义

四种用户画像（`recommender.py` 中 `USER_TEMPLATES`）：

| 画像 | 安全权重 | 舒适权重 | 风景权重 | 最大绕行 | 特色 |
|---|---|---|---|---|---|
| commuter 通勤 | 0.5 | 0.3 | 0.1 | 1.3× | avoid_traffic |
| tourist 游客 | 0.2 | 0.2 | 0.5 | 2.0× | prefer_greenery |
| fitness 健身 | 0.3 | 0.2 | 0.3 | 2.5× | 高速 22km/h |
| family 家庭 | 0.6 | 0.3 | 0.1 | 1.2× | avoid_traffic + greenery |

## 5. 点对点直接搜索（direct_search）

对每种画像运行多个加权变体的 Dijkstra，去重后按画像偏好得分排序。每个变体对边权做不同加权，产生从最短路径到大幅绕行的连续变化（详见 `direct_search.py` 中 `_variant_weight`）。

复杂度 O(K × E log V)，K = 变体数（2~6）。66,220 段规模下单变体 < 1s。

## 6. 穿楼避让与连线去折返（核心修复）

### 6.1 问题根源

路线"穿楼"与"连线反复"源于同一问题：路线展开时未按**边的真实方向与精确几何**拼接坐标，导致：
- 相邻路段方向相反时，坐标链折返（连线反复）
- 路段被拆分后复用原始 seg_id，展开整条路段而非子段（跳线穿楼）

### 6.2 修复方案

1. **边级精确几何**（`build_nx_graph`）：每条子段边存储其精确坐标链 `edge["coords"]`
2. **方向对齐**（`expand_route_to_coords`）：拼接时按"末端距离最近"自动判断正向/反向，保证坐标链连续无折返
3. **建筑相交检测**（`building_avoidance.py`）：STRtree 空间索引检测路线是否穿过建筑，作为最终校验

修复后路线严格贴合真实路网几何，`building_intersections = 0`（不穿楼），坐标链连续无折返。

## 7. NSGA-II 多目标搜索（可选）

通过 `pipeline.run(force_nsga2=True)` 启用，同时优化 4 个目标（总距离、交通压力、−风景、−偏好分）。产生 Pareto 最优路线集，再按画像偏好评分选优。默认关闭，推荐 direct_search（秒级）。

## 8. 磁盘缓存

| 缓存 | 路径 | 作用 |
|---|---|---|
| 路网图缓存 | `database/processed/nx_graph.pkl` | 首次构建（约 30s），后续加载秒级 |
| 路由结果缓存 | `database/cache/bikeflow.db` | 相同起终点/画像查询直接返回 |

## 9. 数据流总览

```
newdata/segments.geojson（含预计算边权）
  │  build_nx_graph（端点吸附 + 路段拆分 + 子段几何）
  ▼
NetworkX 路网图（边含 coords 精确几何）
  │  direct_search（Dijkstra 多变体）
  ▼
Pareto 路线集（节点序列）
  │  expand_route_to_coords（方向对齐展开）+ building_avoidance 检测
  ▼
gateway/api/routes.py（REST API /api/routes/search）
  │
  ▼
frontend SceneView（GeoScene 3D 渲染，Polyline3D 路线 + 建筑白模）
```
