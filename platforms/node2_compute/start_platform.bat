@echo off
setlocal
cd /d "%~dp0"
title Node2 Compute Platform (Port 8502)

echo ============================================================
echo   JingLianZhiXi - Node2 Compute Platform
echo   URL   : http://192.168.20.1:8502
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
  echo        Open: http://192.168.20.1:8502
  echo        Stop the existing window with Ctrl+C before starting a new one.
  pause
  exit /b 0
)

rem ---- make sure Ollama is up (autostart may need a few seconds after reboot) ----
tasklist /FI "IMAGENAME eq ollama.exe" 2>nul | find /I "ollama.exe" >nul
if errorlevel 1 (
  if exist "D:\data\Ollama\ollama app.exe" (
    echo [INFO] Starting Ollama ...
    start "" "D:\data\Ollama\ollama app.exe"
  ) else (
    echo [WARN] Ollama is not running; start it manually before generating reports.
  )
)
powershell -NoProfile -Command "$ok=$false; for($i=0;$i -lt 20;$i++){ try { $c=New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1',11434); $c.Close(); $ok=$true; break } catch { Start-Sleep -Seconds 1 } }; if(-not $ok){ exit 1 }"
if errorlevel 1 echo [WARN] Ollama 11434 is not ready yet; refresh the page after it starts.

rem ---- Node1 share: prefer 192.168.10.1, fall back to legacy 192.168.0.199 ----
set "SHARE10=\\192.168.10.1\JingLianShare"
set "SHARE20=\\192.168.0.199\JingLianShare"
set "NODE1_SHARE="

if exist "%SHARE10%\" goto use_10
echo [WARN] Node1 10.x share not connected. Trying saved credential...
net use "%SHARE10%" /persistent:yes <nul >nul 2>nul
if exist "%SHARE10%\" goto use_10

if exist "%SHARE20%\" goto use_20
net use "%SHARE20%" /persistent:yes <nul >nul 2>nul
if exist "%SHARE20%\" goto use_20

echo.
echo Node1 SMB session is missing (normal after reboot / logoff).
echo Account: 192.168.10.1\jlzx_reader
set /p SHAREPASS=Enter password (leave empty to skip): 
if "%SHAREPASS%"=="" goto share_fail
net use "%SHARE10%" /user:192.168.10.1\jlzx_reader "%SHAREPASS%" /persistent:yes >nul 2>nul
if not exist "%SHARE10%\" goto share_fail
cmdkey /add:192.168.10.1 /user:192.168.10.1\jlzx_reader /pass:"%SHAREPASS%" >nul 2>nul
goto use_10

:use_10
set "NODE1_SHARE=%SHARE10%"
echo [OK] Node1 share: %SHARE10%
goto start

:use_20
set "NODE1_SHARE=%SHARE20%"
echo [OK] Node1 share: %SHARE20% (legacy WLAN path)
goto start

:share_fail
echo [WARN] Node1 share not reachable.
echo        Platform will start with "Node1 not connected"; fix SMB/offline network first.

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
