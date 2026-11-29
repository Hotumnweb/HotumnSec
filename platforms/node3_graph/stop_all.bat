@echo off
chcp 65001 >nul
setlocal
title Node3 图分析平台 停止
echo 停止 Node3 平台工具（8503 -> 7687）...
echo.

REM 先停平台（8503），再停 Neo4j（7687）
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8503" ^| findstr "LISTENING"') do (
    echo 停止平台进程 PID=%%a
    taskkill /PID %%a /F >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":7687" ^| findstr "LISTENING"') do (
    echo 停止 Neo4j 进程 PID=%%a
    taskkill /PID %%a /F >nul 2>&1
)
echo.
netstat -ano | findstr ":8503" | findstr "LISTENING" >nul && echo [警告] 8503 仍在监听 || echo 8503 已停止
netstat -ano | findstr ":7687" | findstr "LISTENING" >nul && echo [警告] 7687 仍在监听 || echo 7687 已停止
ping -n 4 127.0.0.1 >nul
endlocal
