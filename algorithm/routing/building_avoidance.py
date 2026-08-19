"""路线穿楼检测与避让

针对「推荐路线穿楼」问题的最终校验层：虽然 build_nx_graph + expand_route_to_coords
已将路线精确贴合真实路网几何（路网本身不会穿过建筑），但作为兜底，本模块检测
展开后的路线 LineString 是否与建筑 Polygon 相交，用于：
    1. 报告每条路线的穿楼建筑数（供前端展示「已避开建筑」）；
    2. 对穿楼路线施加惩罚，使其在推荐排序中降权。

使用 STRtree 空间索引，可高效处理数万栋建筑。
"""
from typing import List, Optional, Tuple

import geopandas as gpd
from shapely import STRtree
from shapely.geometry import LineString


class BuildingAvoidanceChecker:
    """建筑避让检测器（预构建空间索引，可复用）"""

    def __init__(self, buildings_gdf: gpd.GeoDataFrame):
        self.buildings_gdf = buildings_gdf.reset_index(drop=True)
        geoms = self.buildings_gdf.geometry.tolist()
        self._tree = STRtree(geoms) if geoms else None

    def intersecting_buildings(self, route_coords: List[Tuple[float, float]]) -> List[int]:
        """返回与路线相交的建筑 place_id 列表"""
        if self._tree is None or not route_coords or len(route_coords) < 2:
            return []
        line = LineString([(c[0], c[1]) for c in route_coords])
        if line.is_empty or not line.is_valid:
            return []
        hits = self._tree.query(line, predicate="intersects")
        ids = []
        for idx in hits:
            place_id = self.buildings_gdf.iloc[idx].get("place_id", idx)
            ids.append(int(place_id))
        return ids

    def count_intersections(self, route_coords: List[Tuple[float, float]]) -> int:
        """统计路线穿过的建筑数量"""
        return len(self.intersecting_buildings(route_coords))

    def collision_penalty(self, route_coords: List[Tuple[float, float]],
                          per_building: float = 0.15) -> float:
        """计算穿楼惩罚值 [0, +∞)，每穿一栋楼累加 per_building"""
        n = self.count_intersections(route_coords)
        return n * per_building


def find_building_intersections(
    route_coords: List[Tuple[float, float]],
    buildings_gdf: gpd.GeoDataFrame,
) -> List[int]:
    """便捷函数：一次性检测路线与建筑的交集"""
    checker = BuildingAvoidanceChecker(buildings_gdf)
    return checker.intersecting_buildings(route_coords)
