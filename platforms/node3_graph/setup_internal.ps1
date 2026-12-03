# 一次完成 Node3 内网接入：到 10/20 网段的路由 + Node1 共享映射
# 用法（管理员 PowerShell）：
#   powershell -ExecutionPolicy Bypass -File .\setup_internal.ps1
#   powershell -ExecutionPolicy Bypass -File .\setup_internal.ps1 -ReaderPassword 你的密码
#
# 说明：
# - 路由使用 -p 永久写入，重启后仍在；
# - 无 -ReaderPassword 时只加路由，共享需要你手动 net use；
# - 共享账号为 Node1 的只读账号 jlzx_reader。

param(
    [string]$Gateway = "192.168.30.254",
    [string]$ReaderPassword = ""
)

$ErrorActionPreference = "Continue"
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)

Write-Host "== Node3 内网接入 =="
if ($isAdmin) {
    Write-Host "[1/3] 添加永久路由（10/20 网段 -> $Gateway）"
    route -p add 192.168.10.0 mask 255.255.255.0 $Gateway metric 10 | Out-Null
    route -p add 192.168.20.0 mask 255.255.255.0 $Gateway metric 10 | Out-Null
} else {
    Write-Host "[1/3] 当前不是管理员，跳过加路由（请用管理员 PowerShell 重跑）"
}

Write-Host "[2/3] 检查 Node1/Node2 平台连通性"
"Node1 8501: " + (Test-NetConnection -ComputerName 192.168.10.1 -Port 8501 -InformationLevel Quiet -WarningAction SilentlyContinue)
"Node2 8502: " + (Test-NetConnection -ComputerName 192.168.20.1 -Port 8502 -InformationLevel Quiet -WarningAction SilentlyContinue)

Write-Host "[3/3] Node1 共享映射"
if ($ReaderPassword) {
    cmdkey /add:192.168.10.1 /user:192.168.10.1\jlzx_reader /pass:$ReaderPassword | Out-Null
    net use \\192.168.10.1\JingLianShare $ReaderPassword /user:192.168.10.1\jlzx_reader /persistent:yes | Out-Null
    "\\192.168.10.1\JingLianShare\runtime\tasks : " + (Test-Path "\\192.168.10.1\JingLianShare\runtime\tasks")
    "\\192.168.10.1\JingLianShare\reports : " + (Test-Path "\\192.168.10.1\JingLianShare\reports")
} else {
    "未提供 -ReaderPassword，跳过共享映射；可手动执行："
    "  net use \\192.168.10.1\JingLianShare PASSWORD /user:192.168.10.1\jlzx_reader /persistent:yes"
}
Write-Host "完成。"
