@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=D:\python312\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"

start "" "http://127.0.0.1:8600"
"%PYTHON%" -m http.server 8600 --bind 127.0.0.1
pause
