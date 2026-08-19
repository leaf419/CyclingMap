"""NSGA-II多目标路径搜索"""
import networkx as nx
import numpy as np
import geopandas as gpd
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.operators.sampling.rnd import IntegerRandomSampling
from pymoo.optimize import minimize
from typing import List

from algorithm.config import NSGA2_CFG


def build_nx_graph(segments_gdf: gpd.GeoDataFrame, snap_threshold: float = 15.0) -> nx.Graph:
    """从 segment GeoDataFrame 构建 NetworkX 图（端点吸附 + 路段拆分）

    真实 OSM 道路存在两类拓扑问题：
        1. 共享路口的两条路端点存在浮点偏差，无法精确匹配；
        2. T 型路口：支路端点落在主干道中间而非端点处。
    直接 round 匹配会导致路网图严重分裂（数万个连通分量）。

    这里做标准路网拓扑清理：
        - 端点吸附：距离 < snap_threshold 米的端点合并为同一路口节点；
        - 路段拆分：端点投影到其它路段内部时，在该投影点拆分路段，使支路接入主干道。

    Args:
        segments_gdf: 含 seg_id, length, cost_composite, w_* 列
        snap_threshold: 吸附距离（米）

    Returns:
        NetworkX 无向图, 节点 = 吸附后的路口坐标 (lon, lat)
    """
    from collections import defaultdict

    from pyproj import Transformer
    from scipy.spatial import cKDTree
    from shapely import STRtree
    from shapely.geometry import Point
    from shapely.ops import substring

    G = nx.Graph()

    seg_proj = segments_gdf.to_crs("EPSG:32650")
    geoms_proj = seg_proj.geometry.tolist()
    n = len(geoms_proj)
    rows = segments_gdf.to_dict("records")
    to_wgs = Transformer.from_crs("EPSG:32650", "EPSG:4326", always_xy=True)

    # 端点投影坐标
    eps = np.zeros((2 * n, 2))
    valid = np.zeros(2 * n, dtype=bool)
    for i, g in enumerate(geoms_proj):
        if g is None or len(g.coords) < 2:
            continue
        c = list(g.coords)
        eps[2 * i] = [c[0][0], c[0][1]]
        eps[2 * i + 1] = [c[-1][0], c[-1][1]]
        valid[2 * i] = valid[2 * i + 1] = True

    # 路段空间索引
    seg_tree = STRtree(geoms_proj)

    # 收集每条路段的拆分点（其它端点投影到其内部）
    split_pts = defaultdict(list)  # seg_idx -> [(project_dist, (x, y))]
    for i in range(2 * n):
        if not valid[i]:
            continue
        pt = Point(eps[i])
        hits = seg_tree.query(pt, predicate="dwithin", distance=snap_threshold)
        for h in hits:
            if h == i // 2:
                continue
            if geoms_proj[h].distance(pt) < snap_threshold:
                pd = geoms_proj[h].project(pt)
                pp = geoms_proj[h].interpolate(pd)
                split_pts[h].append((pd, (pp.x, pp.y)))

    # 候选节点：前 2n 个是端点（invalid 位置为占位 None），其后是拆分点
    cand = [tuple(eps[i]) if valid[i] else None for i in range(2 * n)]
    split_index = {}  # (seg_idx, project_dist) -> cand 索引
    for h in range(n):
        for pd, pxy in split_pts[h]:
            split_index[(h, pd)] = len(cand)
            cand.append(pxy)

    cand_arr = np.array([c for c in cand if c is not None])

    # 空间聚类：距离 < snap_threshold 的候选节点合并为同一路口
    tree = cKDTree(cand_arr)
    pairs = tree.query_pairs(r=snap_threshold)

    # 注意：cand_arr 与 cand 中非 None 元素一一对应，需要索引映射
    idx_map = {}  # cand 索引 -> cand_arr 索引
    arr_i = 0
    for ci, c in enumerate(cand):
        if c is not None:
            idx_map[ci] = arr_i
            arr_i += 1

    parent = list(range(len(cand_arr)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, j in pairs:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    # 聚类 root -> 节点坐标（投影均值 → WGS84）
    groups = defaultdict(list)
    for ai in range(len(cand_arr)):
        groups[find(ai)].append(ai)

    node_coord = {}
    for root, members in groups.items():
        pts = cand_arr[members]
        x, y = float(pts[:, 0].mean()), float(pts[:, 1].mean())
        lon, lat = to_wgs.transform(x, y)
        node_coord[root] = (round(lon, 6), round(lat, 6))

    def node_of(cand_i):
        return node_coord[find(idx_map[cand_i])]

    # 建图：每条路段按拆分点拆成子段
    for i in range(n):
        if not valid[2 * i]:
            continue
        row = rows[i]
        # 子段节点序列 + 沿线距离序列
        pts_sorted = sorted(split_pts.get(i, []), key=lambda t: t[0])
        seq_cand = [2 * i]
        seq_dist = [0.0]
        for pd, _ in pts_sorted:
            seq_cand.append(split_index[(i, pd)])
            seq_dist.append(pd)
        seq_cand.append(2 * i + 1)
        seq_dist.append(geoms_proj[i].length)

        seq_nodes = [node_of(ci) for ci in seq_cand]
        for k in range(len(seq_nodes) - 1):
            a, b = seq_nodes[k], seq_nodes[k + 1]
            if a == b:
                continue
            # 子段精确几何（WGS84 坐标链）：沿原路段截取 [seq_dist[k], seq_dist[k+1]] 区间。
            # 展开路线时按此几何逐段拼接，避免「穿楼」（直线跳线）与「连线反复」（方向错乱折返）。
            sub_geom = substring(geoms_proj[i], seq_dist[k], seq_dist[k + 1])
            coords_wgs = []
            for (x, y) in sub_geom.coords:
                lon, lat = to_wgs.transform(x, y)
                coords_wgs.append((round(lon, 6), round(lat, 6)))
            G.add_edge(a, b, **{
                "length": seq_dist[k + 1] - seq_dist[k],
                "cost_composite": row.get("cost_composite", 50.0),
                "f_traffic_stress": row.get("f_traffic_stress", 0.5),
                "v_beauty": row.get("v_beauty", 0.5),
                "w_safety": row.get("w_safety", 0.5),
                "w_scenery": row.get("w_scenery", 0.5),
                "w_comfort": row.get("w_comfort", 0.5),
                "pref_score": row.get("pref_score", 0.5),
                "seg_id": row.get("seg_id", 0),
                "coords": coords_wgs,  # 边级精确几何（解决穿楼/连线反复）
            })

    return G


def evaluate_route(route: list, G: nx.Graph) -> List[float]:
    """评估路线的4个目标函数

    目标:
        f1: 总距离 (最小化)
        f2: 总交通压力 (最小化)
        f3: -总风景 (风景最大化→取负最小化)
        f4: -总偏好分 (偏好最大化→取负最小化)
    """
    if len(route) < 2:
        return [0, 0, 0, 0]

    edges = list(zip(route[:-1], route[1:]))
    total_dist = sum(G[u][v].get("length", 0) for u, v in edges)
    total_stress = sum(G[u][v].get("f_traffic_stress", 0) for u, v in edges)
    total_beauty = sum(G[u][v].get("v_beauty", 0) for u, v in edges)
    total_pref = sum(G[u][v].get("pref_score", 0) for u, v in edges)

    return [total_dist, total_stress, -total_beauty, -total_pref]


class RouteProblem(Problem):
    """NSGA-II路径优化问题"""

    def __init__(self, G: nx.Graph, source, target, max_len: int = 50):
        self.G = G
        self.source = source
        self.target = target
        self.max_len = max_len

        self.nodes = list(G.nodes())
        if source in self.nodes:
            self.nodes.remove(source)
        if target in self.nodes:
            self.nodes.remove(target)

        super().__init__(
            n_var=max_len - 2,
            n_obj=4,
            n_constr=0,
            xl=0,
            xu=max(len(self.nodes) - 1, 0),
            type_var=int,
        )

    def _decode(self, x):
        """解码决策变量为路径"""
        route = [self.source]
        for idx in x:
            if int(idx) < len(self.nodes):
                node = self.nodes[int(idx)]
                if node not in route:
                    route.append(node)
        route.append(self.target)
        return route

    def _evaluate(self, X, out, *args, **kwargs):
        """评估种群"""
        objectives = []
        for x in X:
            route = self._decode(x)
            valid = all(self.G.has_edge(route[i], route[i+1])
                       for i in range(len(route) - 1))
            if valid:
                obj = evaluate_route(route, self.G)
            else:
                obj = [1e6, 1e6, 1e6, 1e6]
            objectives.append(obj)

        out["F"] = np.array(objectives)


def _find_nearest_node(G, coord):
    """找到图中最近的节点（坐标非精确匹配时自动吸附；已是图中节点则直接返回）"""
    if coord in G:  # 传入的已是图中节点（如 int/tuple 节点键）
        return coord
    key = (round(coord[0], 6), round(coord[1], 6))
    if key in G:
        return key
    nodes = np.array(list(G.nodes()))
    dist = np.sqrt(np.sum((nodes - np.array(coord))**2, axis=1))
    return tuple(nodes[np.argmin(dist)])


def nsga2_search(
    G: nx.Graph,
    source,
    target,
    pop_size: int = None,
    n_gen: int = None,
) -> List[List]:
    """执行NSGA-II多目标路径搜索"""
    if pop_size is None:
        pop_size = NSGA2_CFG.pop_size
    if n_gen is None:
        n_gen = NSGA2_CFG.n_gen

    source = _find_nearest_node(G, source)
    target = _find_nearest_node(G, target)

    problem = RouteProblem(G, source, target)

    algorithm = NSGA2(
        pop_size=pop_size,
        sampling=IntegerRandomSampling(),
        crossover=SBX(prob=0.9, eta=15),
        mutation=PM(eta=20),
        eliminate_duplicates=True,
    )

    result = minimize(
        problem,
        algorithm,
        termination=("n_gen", n_gen),
        seed=42,
        verbose=False,
    )

    pareto_routes = []
    for x in result.X:
        route = problem._decode(x)
        valid = all(G.has_edge(route[i], route[i+1])
                   for i in range(len(route) - 1))
        if valid and len(route) >= 2:
            pareto_routes.append(route)

    if not pareto_routes and nx.has_path(G, source, target):
        shortest = nx.shortest_path(G, source, target, weight="cost_composite")
        pareto_routes.append(shortest)

    return pareto_routes
