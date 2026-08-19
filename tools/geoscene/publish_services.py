#!/usr/bin/env python
"""GeoScene Enterprise Server 服务发布脚本（REST API 方式，纯 Python，无需 arcpy）

用途：
    - 数据准备：将 newdata/ 的 GeoJSON 复制/确认为发布数据源
    - 构建 File Geodatabase（比赛推荐交付格式）
    - 上传已生成的 .sd 服务定义文件到 GeoScene Server（REST API）
    - 检查服务发布状态

说明：
    真正「发布带数据的服务」需要 .sd 服务定义文件，该文件由 GeoScene Pro 的 arcpy 生成。
    因此推荐流程是：
        1) 在装有 GeoScene Pro 的机器运行 publish_with_arcpy.py（自动生成 .sd 并发布）
        2) 或先用 Pro 的 arcpy.server.StageService 生成 .sd，再用本脚本 --publish-sd 上传
    （本脚本的 --publish-sd 适用于「只有 Server、无 Pro」的分发场景）

用法：
    python tools/geoscene/publish_services.py --generate        # 准备数据到发布目录
    python tools/geoscene/publish_services.py --build-gdb       # 构建 File GDB
    python tools/geoscene/publish_services.py --check           # 检查服务发布状态
    python tools/geoscene/publish_services.py --publish-sd <sd目录>   # 上传 .sd 并发布
"""
import os
import sys
import json
import logging
import argparse
import shutil
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from algorithm.config import (
    NEWDATA_DIR,
    GEOSCENE_SERVER_URL,
    GEOSCENE_SERVER_TOKEN,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

GEO_DIR = Path(__file__).parent
OUTPUT_DIR = PROJECT_ROOT = Path(__file__).parent.parent.parent
PUBLISH_DIR = GEO_DIR / "data" / "_publish"  # 发布数据暂存目录

# 待发布的 MapServer 服务（对齐 newdata 数据 + server_config.json）
SERVICES = {
    "BikeSegments_MapService": "segments.geojson",
    "BikeStations_MapService": "stations.geojson",
    "BikeBuildings_MapService": "buildings.geojson",
}


def _token() -> str:
    return GEOSCENE_SERVER_TOKEN or os.environ.get("BIKEFLOW_GEOSCENE_SERVER_TOKEN", "")


def generate_outputs():
    """将 newdata 数据复制到发布暂存目录（供 Pro/Server 读取）"""
    logger.info(f"准备发布数据: {NEWDATA_DIR} -> {PUBLISH_DIR}")
    PUBLISH_DIR.mkdir(parents=True, exist_ok=True)
    for svc_name, geo_name in SERVICES.items():
        src = NEWDATA_DIR / geo_name
        if not src.exists():
            logger.warning(f"数据源不存在，跳过: {src}")
            continue
        dst = PUBLISH_DIR / geo_name
        shutil.copy2(src, dst)
        logger.info(f"  ✓ {geo_name}")
    logger.info(f"发布数据就绪: {PUBLISH_DIR}")


def upload_sd(sd_dir: str, server_folder: str = ""):
    """上传 .sd 文件并发布（ArcGIS/GeoScene Server Admin REST API）"""
    server_url = GEOSCENE_SERVER_URL.rstrip("/")
    token = _token()
    if not token:
        logger.error("缺少 GEOSCENE_SERVER_TOKEN，无法上传 .sd。请在 .env 中配置 BIKEFLOW_GEOSCENE_SERVER_TOKEN")
        return

    sd_path = Path(sd_dir)
    if sd_path.is_dir():
        sd_files = list(sd_path.glob("*.sd"))
    else:
        sd_files = [sd_path] if sd_path.suffix == ".sd" else []

    if not sd_files:
        logger.error(f"未在 {sd_dir} 找到 .sd 文件")
        return

    headers = {"Authorization": f"Bearer {token}"}
    for sd_file in sd_files:
        logger.info(f"上传服务定义: {sd_file.name}")
        # 1) 上传 .sd
        with open(sd_file, "rb") as f:
            up = requests.post(
                f"{server_url}/admin/uploads/upload",
                headers=headers,
                files={"file": (sd_file.name, f, "application/octet-stream")},
                params={"f": "json"},
                timeout=120,
            )
        up_json = up.json()
        item_id = up_json.get("item", {}).get("itemID") or up_json.get("itemID")
        if not item_id:
            logger.error(f"上传失败: {up_json}")
            continue

        # 2) 发布
        pub = requests.post(
            f"{server_url}/admin/uploads/{item_id}/publish",
            headers=headers,
            data={"f": "json", "folderName": server_folder, "overwrite": "true"},
            timeout=120,
        )
        logger.info(f"发布结果: {pub.json()}")


def check_services_status() -> dict:
    """检查服务发布状态（REST）"""
    try:
        from gateway.service.geoscene_client import geoscene_client
        return geoscene_client.services_status()
    except ImportError:
        pass

    server_url = GEOSCENE_SERVER_URL.rstrip("/")
    result = {"server": server_url, "available": False, "services": {}}
    try:
        resp = requests.get(f"{server_url}/rest/info?f=json", timeout=5)
        result["available"] = resp.status_code == 200 and "currentVersion" in resp.text
    except Exception:
        pass

    folder = ""  # 空 = 服务发布在根目录
    for key, name in {
        "segments": "BikeSegments_MapService",
        "stations": "BikeStations_MapService",
        "buildings": "BikeBuildings_MapService",
    }.items():
        base = f"{server_url}/rest/services"
        url = f"{base}/{folder}/{name}/MapServer" if folder else f"{base}/{name}/MapServer"
        item = {"name": name, "type": "MapServer", "url": url, "available": False}
        if result["available"]:
            try:
                r = requests.get(f"{url}?f=json", timeout=5)
                item["available"] = r.status_code == 200 and "error" not in r.json()
            except Exception:
                pass
        result["services"][key] = item
    return result


def main():
    parser = argparse.ArgumentParser(description="GeoScene Enterprise 服务发布（REST API）")
    parser.add_argument("--generate", action="store_true", help="准备数据到发布目录")
    parser.add_argument("--build-gdb", action="store_true", help="构建 File Geodatabase")
    parser.add_argument("--check", action="store_true", help="检查服务发布状态")
    parser.add_argument("--publish-sd", metavar="SD_DIR", help="上传 .sd 文件并发布")
    parser.add_argument("--folder", default="", help="Server 文件夹名（空 = 根目录）")
    args = parser.parse_args()

    if args.generate:
        generate_outputs()
        return

    if args.build_gdb:
        from tools.geoscene.build_fgdb import build_fgdb
        build_fgdb(NEWDATA_DIR)
        return

    if args.publish_sd:
        upload_sd(args.publish_sd, args.folder)
        return

    if args.check:
        status = check_services_status()
        logger.info(json.dumps(status, ensure_ascii=False, indent=2))
        if not status.get("available"):
            logger.error("GeoScene Server 不可达，请先启动 GeoScene Enterprise Server")
        else:
            missing = [k for k, v in status.get("services", {}).items() if not v.get("available")]
            if missing:
                logger.warning(f"未发布的服务: {missing}")
                logger.info("请在 GeoScene Pro 环境运行 publish_with_arcpy.py 完成发布")
            else:
                logger.info("✓ 所有 GIS 核心服务均已发布")
        return

    parser.print_help()
    logger.info("\n推荐发布流程:")
    logger.info("  1. 在 GeoScene Pro 环境: python tools/geoscene/publish_with_arcpy.py --publish")
    logger.info("  2. 或无 Pro 环境: 先 StageService 生成 .sd，再 --publish-sd 上传")


if __name__ == "__main__":
    main()
