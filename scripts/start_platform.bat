@echo off
cd /d "%~dp0.."
echo Starting platform supervisor...
echo Keep this window open; minimize it during the event.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_platform.ps1"
pause
