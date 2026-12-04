# Internal LAN self-check for Node3 (no admin required).
# Verifies: routes to Node1/Node2 subnets, Node1 platform 8501, Node2 platform 8502, Node1 share.
# Always exits 0 so the launcher continues; problems are printed as FAIL with hints.

$ErrorActionPreference = "SilentlyContinue"

function Show-Result([string]$Name, [bool]$Ok, [string]$Detail) {
    $mark = if ($Ok) { "OK  " } else { "FAIL" }
    Write-Host ("  {0,-26} {1}  {2}" -f $Name, $mark, $Detail)
}

$route10 = Get-NetRoute -AddressFamily IPv4 | Where-Object { $_.DestinationPrefix -eq "192.168.10.0/24" } | Select-Object -First 1
$route20 = Get-NetRoute -AddressFamily IPv4 | Where-Object { $_.DestinationPrefix -eq "192.168.20.0/24" } | Select-Object -First 1
Show-Result "route 192.168.10.0/24" ([bool]$route10) $(if ($route10) { "via $($route10.NextHop)" } else { "missing: run setup_internal.ps1 as admin" })
Show-Result "route 192.168.20.0/24" ([bool]$route20) $(if ($route20) { "via $($route20.NextHop)" } else { "missing: run setup_internal.ps1 as admin" })

$node1 = Test-NetConnection -ComputerName 192.168.10.1 -Port 8501 -InformationLevel Quiet -WarningAction SilentlyContinue
Show-Result "Node1 8501 (192.168.10.1)" $node1 $(if ($node1) { "" } else { "Node1 platform not listening on 8501" })

$node2 = Test-NetConnection -ComputerName 192.168.20.1 -Port 8502 -InformationLevel Quiet -WarningAction SilentlyContinue
Show-Result "Node2 8502 (192.168.20.1)" $node2 $(if ($node2) { "" } else { "Node2 platform not listening on 8502" })

$shareOk = Test-Path "\\192.168.10.1\JingLianShare"
Show-Result "Node1 share" $shareOk $(if ($shareOk) { "" } else { "not connected: net use \\192.168.10.1\JingLianShare /persistent:yes" })

if ($route10 -and $route20 -and $node1 -and $node2 -and $shareOk) {
    Write-Host "  Internal LAN: all OK" -ForegroundColor Green
} else {
    Write-Host "  Internal LAN: problems found (see above)" -ForegroundColor Yellow
}
exit 0
