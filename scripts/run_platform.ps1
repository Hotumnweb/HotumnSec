param(
    [int]$Port = 8501
)

$ErrorActionPreference = "Continue"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$Python = "C:\Users\Hotumn\.conda\envs\fraud_agent\python.exe"
$Streamlit = "C:\Users\Hotumn\.conda\envs\fraud_agent\Scripts\streamlit.exe"
$Log = Join-Path $env:TEMP "jinglianzhixi-platform.log"

function Write-Log([string]$Message) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Add-Content -Path $Log -Value $line -Encoding UTF8
    Write-Host $line
}

Write-Log "=== platform supervisor start ==="
Write-Log "cwd=$ProjectRoot port=$Port"
Write-Log "log=$Log"

while ($true) {
    Write-Log "starting streamlit..."
    & $Streamlit run app.py `
        --server.port $Port `
        --server.address 0.0.0.0 `
        --server.headless true `
        --server.runOnSave false *>> $Log
    $code = $LASTEXITCODE
    Write-Log "streamlit exited code=$code; restarting in 2s"
    Start-Sleep -Seconds 2
}
