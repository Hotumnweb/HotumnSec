param(
    [int]$Port = 8501
)

$ErrorActionPreference = "Continue"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$Streamlit = "C:\Users\Hotumn\.conda\envs\fraud_agent\Scripts\streamlit.exe"
$BindAddress = "192.168.10.1"
$SupLog = Join-Path $env:TEMP "jinglianzhixi-platform.supervisor.log"
$OutLog = Join-Path $env:TEMP "jinglianzhixi-platform.out.log"
$ErrLog = Join-Path $env:TEMP "jinglianzhixi-platform.err.log"

function Write-Log([string]$Message) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Add-Content -Path $SupLog -Value $line -Encoding UTF8
    Write-Host $line
}

function Test-Listening([string]$TargetAddress, [int]$TargetPort) {
    $client = $null
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $client.Connect($TargetAddress, $TargetPort)
        return $true
    } catch {
        return $false
    } finally {
        if ($client) { $client.Close() }
    }
}

Write-Log "=== platform supervisor start ==="
Write-Log "cwd=$ProjectRoot port=$Port"

while ($true) {
    Write-Log "starting streamlit..."
    # Start as a child process so we can detect both "process exited" and
    # "process alive but socket no longer accepting connections".
    $proc = Start-Process -FilePath $Streamlit `
        -ArgumentList @(
            "run", "app.py",
            "--server.port", "$Port",
            "--server.address", "$BindAddress",
            "--server.headless", "true",
            "--server.runOnSave", "false"
        ) `
        -WorkingDirectory $ProjectRoot `
        -WindowStyle Hidden `
        -PassThru `
        -RedirectStandardOutput $OutLog `
        -RedirectStandardError $ErrLog

    $unhealthy = 0
    $lastCheck = Get-Date
    while ($true) {
        Start-Sleep -Seconds 10
        $proc.Refresh()
        if ($proc.HasExited) {
            Write-Log "streamlit exited code=$($proc.ExitCode)"
            break
        }

        # Give the server time to bind; after that require a real listening socket.
        if (((Get-Date) - $lastCheck).TotalSeconds -ge 15) {
            if (Test-Listening -TargetAddress $BindAddress -TargetPort $Port) {
                $unhealthy = 0
            } else {
                $unhealthy += 1
                Write-Log "health: no listener on $Port ($unhealthy/3)"
                if ($unhealthy -ge 3) {
                    Write-Log "streamlit process is alive but socket is dead; killing tree"
                    & taskkill /PID $proc.Id /T /F 2>&1 | Out-Null
                    break
                }
            }
        }
    }

    if (-not $proc.HasExited) {
        & taskkill /PID $proc.Id /T /F 2>&1 | Out-Null
    }
    Write-Log "restarting in 3s"
    Start-Sleep -Seconds 3
}
