# 运行 Node2 算力中心平台（默认 8502）
#
# 用法：
#   .\run_platform.ps1
#   .\run_platform.ps1 -Node1Share '\\192.168.10.1\JingLianShare'
#   .\run_platform.ps1 -Port 8502
#
# 说明：默认优先使用 10 网段 Node1 共享，失败时回退旧 0 网段；也可用 -Node1Share 指定。

param(
    [int]$Port = 8502,
    [string]$Node1Share = ""
)

$ErrorActionPreference = "Continue"
$PlatformDir = Split-Path -Parent $PSCommandPath
Set-Location $PlatformDir

if (-not $Node1Share) {
    foreach ($candidate in @('\\192.168.10.1\JingLianShare', '\\192.168.0.199\JingLianShare')) {
        if (Test-Path $candidate) {
            $Node1Share = $candidate
            break
        }
    }
}

if ($Node1Share) {
    $env:NODE1_SHARE = $Node1Share
    Write-Host "NODE1_SHARE = $env:NODE1_SHARE"
} else {
    Write-Host "[WARN] 未找到可用的 Node1 共享；平台会显示未连接"
}

Write-Host "启动算力中心平台：http://192.168.20.1:$Port"
python -m streamlit run app.py --server.port $Port --server.address 0.0.0.0 --server.headless true --server.runOnSave false
