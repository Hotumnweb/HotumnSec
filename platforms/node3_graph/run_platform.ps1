# Node3 图分析平台启动脚本
# 用法（PowerShell）：
#   cd platforms\node3_graph
#   .\run_platform.ps1
# 或手动：
#   streamlit run app.py --server.port 8503 --server.address 0.0.0.0

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host "Node3 图分析平台 / 端口 8503 / 只读 Neo4j" -ForegroundColor Cyan
Write-Host "Neo4j 期望地址: bolt://127.0.0.1:7687（可在 config.json 或 .env 修改）" -ForegroundColor DarkGray

$python = "python"
if (Test-Path "D:\Python314\python.exe") {
    $python = "D:\Python314\python.exe"
}

& $python -m streamlit run app.py --server.port 8503 --server.address 0.0.0.0
