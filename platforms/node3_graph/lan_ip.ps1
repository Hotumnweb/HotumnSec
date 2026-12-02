# 输出本机对内网可用的 IPv4 地址，供 run.cmd 显示访问地址。
# 规则：优先 192.168.30.*（练习用内网），否则取第一个非虚拟网卡地址。
$ErrorActionPreference = "SilentlyContinue"
$addrs = Get-NetIPAddress -AddressFamily IPv4 | Where-Object {
    $_.IPAddress -ne "127.0.0.1" -and $_.IPAddress -notlike "169.254.*"
}
$preferred = $addrs | Where-Object { $_.IPAddress -like "192.168.30.*" } | Select-Object -First 1
if (-not $preferred) {
    $preferred = $addrs | Where-Object {
        $_.InterfaceAlias -notlike "VMware*" -and $_.InterfaceAlias -notlike "*Loopback*"
    } | Select-Object -First 1
}
if ($preferred) {
    Write-Output $preferred.IPAddress
} else {
    Write-Output "127.0.0.1"
}
