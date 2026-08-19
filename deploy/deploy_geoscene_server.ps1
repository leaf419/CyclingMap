# ============================================================
# BikeFlow v3 — GeoScene Server 服务发布部署脚本（在虚拟机运行）
# 说明: 在安装了 GeoScene Pro / Server 的虚拟机（Windows）上运行本脚本，
#       完成数据准备、File GDB 构建、地图服务发布与验证。
# 用法:  powershell -ExecutionPolicy Bypass -File deploy\deploy_geoscene_server.ps1
#       可选参数:
#         -ServerUrl     GeoScene Server 地址（默认 https://localhost:6443/arcgis）
#         -ServerUser    Server 管理员账号（默认 siteadmin）
#         -ServerPassword Server 管理员密码
#         -SkipPublish   仅准备数据与构建 GDB，不发布服务
# ============================================================
param(
    [string]$ServerUrl = "https://localhost:6443/arcgis",
    [string]$ServerUser = "siteadmin",
    [string]$ServerPassword = "",
    [string]$ServerToken = "",
    [switch]$SkipPublish
)

$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Write-Step($msg) {
    Write-Host ""
    Write-Host "==> $msg" -ForegroundColor Green
}

Write-Host ""
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "  BikeFlow v3 — GeoScene Server 服务发布" -ForegroundColor Cyan
Write-Host "  (比赛规则第5条: GIS 核心必须基于 GeoScene Server)" -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan

# ── 1) 检查 GeoScene Server 可达性 ──
Write-Step "[1/5] 检查 GeoScene Server 可达性 ($ServerUrl)"
$infoUrl = "$ServerUrl/rest/info?f=json"
try {
    $resp = Invoke-WebRequest -Uri $infoUrl -UseBasicParsing -TimeoutSec 10
    if ($resp.StatusCode -eq 200 -and $resp.Content -match "currentVersion") {
        $ver = ($resp.Content | ConvertFrom-Json).currentVersion
        Write-Host "      GeoScene Server 可达，版本 $ver" -ForegroundColor Green
    } else {
        Write-Host "      响应异常，请检查 Server 是否启动" -ForegroundColor Red
    }
} catch {
    Write-Host "      无法连接 GeoScene Server: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "      请确认: 1) Server 已启动 2) 防火墙放行 6443 3) URL 正确" -ForegroundColor Yellow
    if (-not $SkipPublish) {
        Write-Host "      将跳过服务发布，仅准备数据。" -ForegroundColor Yellow
        $SkipPublish = $true
    }
}

# ── 2) 准备数据（确认 newdata 存在）──
Write-Step "[2/5] 准备数据 (newdata)"
if (-not (Test-Path "$Root\newdata\segments.geojson")) {
    Write-Host "      未找到 newdata\segments.geojson，请先放置最新数据" -ForegroundColor Red
    exit 1
}
Write-Host "      数据就绪: segments / stations / buildings" -ForegroundColor Green

# ── 3) 配置 .env（供网关连接 GeoScene Server）──
Write-Step "[3/5] 配置网关环境变量 (.env)"
if (-not (Test-Path "$Root\.env")) {
    if (Test-Path "$Root\.env.example") { Copy-Item "$Root\.env.example" "$Root\.env" }
}
# 用参数覆盖 .env 中的 GeoScene Server 配置
if (Test-Path "$Root\.env") {
    $envContent = Get-Content "$Root\.env" -Raw -Encoding UTF8
    $envContent = $envContent -replace '(?m)^BIKEFLOW_GEOSCENE_SERVER_URL=.*$', "BIKEFLOW_GEOSCENE_SERVER_URL=$ServerUrl"
    if ($ServerToken) {
        $envContent = $envContent -replace '(?m)^BIKEFLOW_GEOSCENE_SERVER_TOKEN=.*$', "BIKEFLOW_GEOSCENE_SERVER_TOKEN=$ServerToken"
    }
    Set-Content "$Root\.env" -Value $envContent -Encoding UTF8
    Write-Host "      已写入 .env: BIKEFLOW_GEOSCENE_SERVER_URL=$ServerUrl" -ForegroundColor Green
}

# ── 4) 构建 File GDB + 发布服务 ──
Write-Step "[4/5] 构建 File GDB 并发布服务"
# 探测 arcgispro-py3 环境（GeoScene Pro 内置 Python）
$proPythonCandidates = @(
    "C:\Program Files\GeoScene\Pro\bin\Python\envs\arcgispro-py3\python.exe",
    "C:\Program Files\ArcGIS\Pro\bin\Python\envs\arcgispro-py3\python.exe"
)
$proPython = $null
foreach ($c in $proPythonCandidates) {
    if (Test-Path $c) { $proPython = $c; break }
}

if ($proPython -and -not $SkipPublish) {
    Write-Host "      检测到 GeoScene Pro Python: $proPython" -ForegroundColor Green
    Write-Host "      使用 arcpy 发布（需在 publish_with_arcpy.py 的 CONFIG 区填写账号密码）" -ForegroundColor Yellow
    & $proPython "$Root\tools\geoscene\publish_with_arcpy.py" --publish
} else {
    Write-Host "      未检测到 GeoScene Pro 环境，仅构建 File GDB 交付包" -ForegroundColor Yellow
    python "$Root\tools\geoscene\build_fgdb.py" --output-dir "$Root\newdata"
    if (-not $SkipPublish) {
        Write-Host ""
        Write-Host "      发布方式提示:" -ForegroundColor Yellow
        Write-Host "        A) 在装有 GeoScene Pro 的机器上，打开 Pro -> Python 窗口" -ForegroundColor White
        Write-Host "           运行 tools\geoscene\publish_with_arcpy.py 的 run_publish()" -ForegroundColor White
        Write-Host "        B) 或先用 Pro 的 arcpy 生成 .sd，再运行 publish_services.py --publish-sd" -ForegroundColor White
    }
}

# ── 5) 验证服务发布状态 ──
Write-Step "[5/5] 验证服务发布状态"
python "$Root\tools\geoscene\publish_services.py" --check

Write-Host ""
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "  部署完成。后续:" -ForegroundColor Cyan
Write-Host "  1. 启动网关:    deploy\start_gateway.ps1" -ForegroundColor White
Write-Host "  2. 验证服务:    $ServerUrl/rest/services" -ForegroundColor White
Write-Host "  3. 前端:        配置 Vite 代理 /api 到网关，或托管 frontend/dist" -ForegroundColor White
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host ""
