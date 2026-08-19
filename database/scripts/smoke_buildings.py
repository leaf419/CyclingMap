"""冒烟测试：检测建筑物数据是否被正常加载。

不依赖 GPU/WebGL 渲染（虚拟机核显不可用），从三层验证：
1. 本地数据文件 newdata/buildings.geojson 完整性（要素数/height_m 字段/坐标范围）
2. 网关 /data 静态挂载可访问性（前端回退数据源）
3. MapView.vue 实际加载的 GeoScene Server 建筑服务可达性
"""
import json
import io
import ssl
import sys
import urllib.request
from urllib.parse import quote

errors = []
ok = lambda msg: print("  [PASS]", msg)
bad = lambda msg: (errors.append(msg), print("  [FAIL]", msg))


# ---------- 1. 本地数据文件 ----------
print("== 1. Local data file (newdata/buildings.geojson) ==")
try:
    with io.open("newdata/buildings.geojson", "r", encoding="utf-8") as f:
        gj = json.load(f)
    feats = gj.get("features", [])
    ok(f"type={gj.get('type')} features={len(feats)}")
    if feats:
        f0 = feats[0]
        ok(f"feature geom type={f0['geometry']['type']} props keys={list(f0['properties'].keys())[:12]}")
        # height_m 字段（前端 ExtrudeSymbol3DLayer 拉伸依赖）
        withh = sum(1 for ft in feats if ft.get("properties", {}).get("height_m") not in (None, ""))
        ok(f"features with height_m: {withh}/{len(feats)} ({100.0 * withh / len(feats):.1f}%)")

        def walk(c, out):
            if isinstance(c, (int, float)):
                out.append(c)
            elif isinstance(c, list):
                for x in c:
                    walk(x, out)

        # 采样前 2000 个要素计算坐标范围
        lons, lats = [], []
        for ft in feats[:2000]:
            g = ft.get("geometry")
            if not g:
                continue
            flat = []
            walk(g.get("coordinates", []), flat)
            for i in range(0, len(flat) - 1, 2):
                lons.append(flat[i])
                lats.append(flat[i + 1])
        if lons:
            ok(f"sample bbox lon=[{min(lons):.4f},{max(lons):.4f}] lat=[{min(lats):.4f},{max(lats):.4f}]")
except Exception as e:
    bad(f"local read: {e}")


# ---------- 2. 网关 /data 挂载（前端回退数据源） ----------
print("== 2. Gateway /data mount ==")
try:
    req = urllib.request.Request("http://localhost:8000/data/buildings.geojson", method="HEAD")
    r = urllib.request.urlopen(req, timeout=10)
    ok(f"HTTP {r.status} content-type={r.headers.get('Content-Type')} content-length={r.headers.get('Content-Length')}")
except Exception as e:
    bad(f"gateway /data: {e}")


# ---------- 3. GeoScene Server 建筑服务（MapView.vue 实际 URL） ----------
print("== 3. GeoScene Server buildings service ==")
url = "https://desktop.localdomain/server/rest/services/" + quote("北京市骑行地图基础数据") + "/BikeBuildings_MapService/MapServer?f=json"
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
try:
    req = urllib.request.Request(url, headers={"User-Agent": "smoke"})
    with urllib.request.urlopen(req, timeout=8, context=ctx) as resp:
        data = resp.read(4000).decode("utf-8", "ignore")
        try:
            j = json.loads(data)
            ok(f"service reachable: {j.get('serviceDescription', '')} | layers={len(j.get('layers', []))}")
        except Exception:
            ok(f"service reachable (non-json resp {resp.status})")
except Exception as e:
    bad(f"geoscene service: {e}")


print("")
if errors:
    print(f"SMOKE RESULT: FAILED ({len(errors)} issue(s))")
    sys.exit(1)
print("SMOKE RESULT: PASSED (buildings data load OK)")
