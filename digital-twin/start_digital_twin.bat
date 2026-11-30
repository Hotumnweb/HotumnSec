@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=D:\python312\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"

if not exist "vendor\three.module.js" (
  echo Three.js vendor not found. Run: npm install
  pause
  exit /b 1
)

start "" "http://127.0.0.1:8600"
"%PYTHON%" -m http.server 8600 --bind 127.0.0.1
pause
