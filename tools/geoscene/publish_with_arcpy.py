#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""GeoScene Server 服务发布脚本（在 GeoScene Pro 的 arcgispro-py3 环境运行）

将 newdata/ 中的最新数据（街道段 / 停车点 / 建筑）发布为 GeoScene Enterprise Server
地图服务（MapServer），满足比赛「服务器端 GIS 核心必须基于 GeoScene」的强制要求。

运行前提：
    1. 已安装 GeoScene Pro（或 ArcGIS Pro），并使用其内置 Python（arcgispro-py3）
    2. GeoScene Enterprise Server 已启动，且防火墙放行 6443 端口
    3. 已按 config 区填写 Server 地址与管理员账号（或 Token）

两种运行方式：
    A) GeoScene Pro 内：打开 Python 窗口，粘贴运行本脚本（aprx = "CURRENT"）
    B) 命令行（无界面）：
        "C:\\Program Files\\GeoScene\\Pro\\bin\\Python\\envs\\arcgispro-py3\\python.exe" publish_with_arcpy.py

用法：
    python publish_with_arcpy.py --check          # 仅检查 arcpy 环境
    python publish_with_arcpy.py --build-gdb      # 仅构建 File GDB（不发布）
    python publish_with_arcpy.py --publish        # 构建 GDB 并发布全部服务
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

# ────────────────────────────────────────────────────────────────
# 配置区（请按你的虚拟机环境修改）
# ────────────────────────────────────────────────────────────────
CONFIG = {
    # GeoScene Server 站点地址（注意保留 /arcgis 后缀，端口默认 6443）
    "server_url": "https://<你的虚拟机IP>:6443/arcgis",
    # Server 管理员账号（GeoScene Server 内置账号，如 siteadmin）
    "server_user": "siteadmin",
    "server_password": "<管理员密码>",
    # 或直接使用 Token（二选一；Token 优先）
    "server_token": "",

    # 数据目录（GeoJSON 来源，默认项目 newdata/）
    "data_dir": "",  # 留空则自动定位到项目 newdata/

    # 发布到 Server 的文件夹（None 表示根目录，服务 URL 与 geoscene_client 一致）
    "server_folder": None,
    # 覆盖已存在的同名服务
    "overwrite": True,
}

# 要素类定义：服务名 -> (要素类名, GeoJSON 文件名, 几何类型, 服务描述)
SERVICES = {
    "BikeSegments_MapService": {
        "fc": "StreetSegments",
        "geojson": "segments.geojson",
        "geometry": "POLYLINE",
        "description": "北京六区骑行街道段（含安全/舒适/风景/综合成本四维边权）",
    },
    "BikeStations_MapService": {
        "fc": "BikeStations",
        "geojson": "stations.geojson",
        "geometry": "POINT",
        "description": "北京共享单车停车点（3293 个站点）",
    },
    "BikeBuildings_MapService": {
        "fc": "Buildings",
        "geojson": "buildings.geojson",
        "geometry": "POLYGON",
        "description": "北京六区建筑轮廓（3D 白模 height_m 拉伸）",
    },
}

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
GDB_DIR = Path(__file__).resolve().parent / "data"
GDB_PATH = GDB_DIR / "BikeFlow.gdb"


def resolve_data_dir() -> Path:
    if CONFIG["data_dir"]:
        return Path(CONFIG["data_dir"])
    return PROJECT_ROOT / "newdata"


def check_arcpy() -> bool:
    try:
        import arcpy  # noqa: F401
        return True
    except ImportError:
        return False


def build_fgdb(data_dir: Path) -> Path:
    """将 newdata GeoJSON 导入 File Geodatabase（比赛推荐交付格式）"""
    import arcpy

    arcpy.env.overwriteOutput = True
    if GDB_PATH.exists():
        shutil.rmtree(str(GDB_PATH))
    GDB_DIR.mkdir(parents=True, exist_ok=True)
    arcpy.management.CreateFileGDB(str(GDB_DIR), "BikeFlow.gdb")
    print(f"[GDB] 已创建 File Geodatabase: {GDB_PATH}")

    sr = arcpy.SpatialReference(4326)
    for svc_name, meta in SERVICES.items():
        geo_file = data_dir / meta["geojson"]
        if not geo_file.exists():
            print(f"[GDB] 跳过 {meta['fc']}: 数据源不存在 {geo_file}")
            continue
        out_fc = str(GDB_PATH / meta["fc"])
        print(f"[GDB] 导入 {meta['geojson']} -> {meta['fc']}")
        arcpy.conversion.JSONToFeatures(str(geo_file), out_fc, meta["geometry"])
        try:
            arcpy.management.DefineProjection(out_fc, sr)
        except Exception:
            pass
    return GDB_PATH


def create_server_connection(conn_dir: Path, arcpy_module) -> str:
    """创建 GeoScene Server 发布连接文件（.ags），返回连接文件路径"""
    conn_file = str(conn_dir / "BikeFlow_Server.ags")
    if os.path.exists(conn_file):
        return conn_file

    conn_dir.mkdir(parents=True, exist_ok=True)
    try:
        # ArcGIS Pro 2.x / GeoScene Pro 的 Server 连接创建 API
        arcpy_module.mapping.CreateGISServerConnectionFile(
            "PUBLISH_GIS_SERVICES",       # 连接用途
            str(conn_dir),                # 保存目录
            CONFIG["server_url"],         # Server 地址
            "ARCGIS_SERVER",              # 服务器类型
            CONFIG["server_user"],        # 用户名
            CONFIG["server_password"],    # 密码
            True,                         # 保存用户名密码
        )
        print(f"[CONN] 已创建 Server 连接文件: {conn_file}")
    except Exception as e:
        print(f"[CONN] 创建连接文件失败: {e}")
        print("[CONN] 请确认 server_url / server_user / server_password 正确")
        raise
    return conn_file


def publish_service(arcpy_module, map_obj, service_name: str, meta: dict, conn_file: str, out_dir: Path) -> bool:
    """发布单个 MapServer 服务（CreateWebLayerSDDraft -> Stage -> Upload）"""
    try:
        sddraft = str(out_dir / f"{service_name}.sddraft")
        sd = str(out_dir / f"{service_name}.sd")

        # 生成服务定义草稿（STANDALONE_SERVER 表示独立 Server，非 Portal 托管）
        arcpy_module.mp.CreateWebLayerSDDraft(
            map_obj,
            sddraft,
            service_name,
            "STANDALONE_SERVER",
            copy_data_to_server=True,
            folder_name=CONFIG["server_folder"],
            summary=meta["description"],
            tags="bike,geoscene,routing",
            description=meta["description"],
            credits="BikeFlow",
            use_limitations="",
            overwrite_existing_service=CONFIG["overwrite"],
        )
        print(f"[PUB] 生成草稿: {sddraft}")

        # Stage 生成 .sd
        arcpy_module.server.StageService(sddraft, sd)
        print(f"[PUB] Stage 完成: {sd}")

        # 上传并发布
        arcpy_module.server.UploadServiceDefinition(sd, conn_file)
        print(f"[PUB] ✓ 服务已发布: {service_name}")
        return True
    except Exception as e:
        print(f"[PUB] ✗ 发布失败 {service_name}: {e}")
        return False


def run_publish(data_dir: Path):
    import arcpy
    import arcpy.mp as mp

    out_dir = GDB_DIR / "_publish"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1) 构建 File GDB
    gdb = build_fgdb(data_dir)

    # 2) 创建 Server 连接
    conn_file = create_server_connection(out_dir, arcpy)

    # 3) 创建临时工程 + 地图，加载全部要素类
    aprx = mp.ArcGISProject("CURRENT") if _has_current_project() else None
    if aprx is None:
        # 无 GUI 环境：新建内存工程（临时 aprx）
        temp_aprx = str(out_dir / "_publish.aprx")
        aprx = mp.ArcGISProject(temp_aprx) if os.path.exists(temp_aprx) else mp.ArcGISProject("CURRENT")

    m = aprx.listMaps()[0] if aprx.listMaps() else aprx.createMap("BikeFlow")
    for svc_name, meta in SERVICES.items():
        fc_path = str(gdb / meta["fc"])
        if os.path.exists(fc_path) or arcpy.Exists(fc_path):
            m.addDataFromPath(fc_path)

    # 4) 逐服务发布（每个服务单独 SDDraft，保证要素类独立）
    success = 0
    for svc_name, meta in SERVICES.items():
        fc_path = str(gdb / meta["fc"])
        if not arcpy.Exists(fc_path):
            print(f"[PUB] 跳过 {svc_name}: 要素类不存在")
            continue
        if publish_service(arcpy, m, svc_name, meta, conn_file, out_dir):
            success += 1

    print(f"\n[PUB] 发布完成: {success}/{len(SERVICES)} 个服务成功")
    print("[PUB] 验证:")
    base = CONFIG["server_url"].rstrip("/")
    folder = CONFIG["server_folder"]
    for svc_name in SERVICES:
        url = f"{base}/rest/services/{folder}/{svc_name}/MapServer" if folder else f"{base}/rest/services/{svc_name}/MapServer"
        print(f"  {url}?f=json")


def _has_current_project() -> bool:
    """判断是否在 Pro GUI 内运行（有无 CURRENT 工程）"""
    try:
        import arcpy.mp as mp
        aprx = mp.ArcGISProject("CURRENT")
        return True
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(description="GeoScene Server 服务发布（arcpy）")
    parser.add_argument("--check", action="store_true", help="仅检查 arcpy 环境")
    parser.add_argument("--build-gdb", action="store_true", help="仅构建 File GDB")
    parser.add_argument("--publish", action="store_true", help="构建 GDB 并发布全部服务")
    args = parser.parse_args()

    if not check_arcpy():
        print("[ERR] 未检测到 arcpy，请在 GeoScene Pro 的 arcgispro-py3 环境运行")
        print("      示例：\"C:\\Program Files\\GeoScene\\Pro\\bin\\Python\\envs\\arcgispro-py3\\python.exe\" publish_with_arcpy.py --publish")
        sys.exit(1)

    data_dir = resolve_data_dir()
    print(f"[i] 数据目录: {data_dir}")
    print(f"[i] Server: {CONFIG['server_url']}")

    if args.check:
        print("[OK] arcpy 环境可用")
        print(f"[i] 待发布服务: {', '.join(SERVICES.keys())}")
        return

    if args.build_gdb:
        build_fgdb(data_dir)
        return

    if args.publish:
        run_publish(data_dir)
        return

    parser.print_help()


if __name__ == "__main__":
    main()
