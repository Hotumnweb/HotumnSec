@echo off
setlocal
cd /d "%~dp0"
title Node2 Compute Platform (Port 8502)

echo ============================================================
echo   JingLianZhiXi - Node2 Compute Platform
echo   Local : http://127.0.0.1:8502
echo   LAN   : http://192.168.0.200:8502
echo ============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] python not found in PATH.
  echo         Install Python or add it to PATH, then retry.
  pause
  exit /b 1
)

python -c "import streamlit" >nul 2>nul
if errorlevel 1 (
  echo [ERROR] streamlit is not installed for this Python.
  echo         Run: python -m pip install -r requirements.txt
  pause
  exit /b 1
)

if exist "\\192.168.0.199\JingLianShare\" (
  echo [OK] Node1 share reachable.
) else (
  echo [WARN] Node1 share not reachable.
  echo        The platform will show "Node1 not connected" until SMB is back.
)
echo.
echo Starting Streamlit on port 8502 ...
echo Keep this window open. Press Ctrl+C to stop.
echo.

python -m streamlit run app.py --server.port 8502 --server.address 0.0.0.0 --server.headless true --server.runOnSave false
set "CODE=%errorlevel%"
echo.
echo Streamlit exited with code %CODE%.
pause
