@echo off
setlocal
cd /d "%~dp0"
title Node2 Compute Platform - Clean Data

echo ============================================================
echo   Node2 Compute Platform - clean runtime data
echo   Folder: %CD%\artifacts
echo ============================================================
echo.
echo This will delete:
echo   - generated reports (*.md / *.json)
echo   - uploaded evidence and ops_log.jsonl
echo   - screenshots and streamlit logs
echo   - __pycache__ folders
echo.
echo Node1 share is read-only here and will NOT be touched.
echo.

powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8502 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 echo [WARN] Platform is still running on 8502. Stop it with Ctrl+C first.

if /I "%~1"=="/y" goto clean

set /p CONFIRM=Type Y to continue: 
if /I not "%CONFIRM%"=="Y" (
  echo Cancelled.
  pause
  exit /b 0
)

:clean
echo.
echo Cleaning ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$root = Join-Path (Get-Location) 'artifacts'; if (Test-Path -LiteralPath $root) { Get-ChildItem -LiteralPath $root -Force | Where-Object { $_.Name -notin @('.gitignore','.gitkeep') } | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue }; Get-ChildItem -LiteralPath (Get-Location) -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue; Write-Host '[OK] artifacts cleaned'"

if errorlevel 1 (
  echo [ERROR] Clean failed.
  pause
  exit /b 1
)

echo.
echo [OK] Done. Start the platform with start_platform.bat
if /I "%~1"=="/y" exit /b 0
pause
