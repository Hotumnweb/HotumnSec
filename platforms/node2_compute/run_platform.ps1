# 运行 Node2 算力中心平台（默认 8502）
#
# 用法：
#   .\run_platform.ps1
#   .\run_platform.ps1 -Node1Share '\\192.168.0.199\JingLianShare'
#   .\run_platform.ps1 -Port 8502
#
# 说明：平台默认读取 Node1 共享目录（环境变量 NODE1_SHARE / config.json / 默认 UNC）。
# 本地测试数据只用于开发自测，需显式指定，平台不会默认使用。

param(
    [int]$Port = 8502,
    [string]$Node1Share = ""
)

$ErrorActionPreference = "Continue"
$PlatformDir = Split-Path -Parent $PSCommandPath
Set-Location $PlatformDir

if ($Node1Share) {
    $env:NODE1_SHARE = $Node1Share
}
if ($env:NODE1_SHARE) {
    Write-Host "NODE1_SHARE = $env:NODE1_SHARE"
} else {
    Write-Host "NODE1_SHARE 未显式设置：按 config.json / 默认 UNC 读取 Node1"
}

Write-Host "启动算力中心平台：http://127.0.0.1:$Port"
python -m streamlit run app.py --server.port $Port --server.address 0.0.0.0 --server.headless true --server.runOnSave false
