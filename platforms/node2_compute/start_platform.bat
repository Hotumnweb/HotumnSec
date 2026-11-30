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

powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8502 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 (
  echo [INFO] Platform is already running on port 8502.
  echo        Open: http://127.0.0.1:8502
  echo        Stop the existing window with Ctrl+C before starting a new one.
  pause
  exit /b 0
)

set "SHARE=\\192.168.0.199\JingLianShare"

if exist "%SHARE%\" goto share_ok

echo [WARN] Node1 share not connected. Trying saved credential...
net use "%SHARE%" /persistent:yes <nul >nul 2>nul
if exist "%SHARE%\" goto share_ok

echo.
echo Node1 SMB session is missing (normal after reboot / logoff).
echo Account: 192.168.0.199\jlzx_reader
set /p SHAREPASS=Enter password (leave empty to skip): 
if "%SHAREPASS%"=="" goto share_fail
net use "%SHARE%" /user:192.168.0.199\jlzx_reader "%SHAREPASS%" /persistent:yes >nul 2>nul
if exist "%SHARE%\" (
  cmdkey /add:192.168.0.199 /user:192.168.0.199\jlzx_reader /pass:"%SHAREPASS%" >nul 2>nul
  goto share_ok
)
:share_fail
echo [WARN] Node1 share still not reachable.
echo        The platform will show "Node1 not connected"; upload evidence or fix SMB first.
goto start
:share_ok
echo [OK] Node1 share reachable.
:start
echo.
echo Starting Streamlit on port 8502 ...
echo Keep this window open. Press Ctrl+C to stop.
echo.

python -m streamlit run app.py --server.port 8502 --server.address 0.0.0.0 --server.headless true --server.runOnSave false
set "CODE=%errorlevel%"
echo.
echo Streamlit exited with code %CODE%.
pause
