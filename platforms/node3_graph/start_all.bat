@echo off
chcp 65001 >nul
setlocal
title Node3 图分析平台 一键启动
set "PLATFORM_DIR=D:\jlzx_node3\platforms\node3_graph"
set "PYTHON=D:\Python314\python.exe"
set "NEO4J_START=E:\neo4j\start-neo4j.bat"
set "URL=http://127.0.0.1:8503"

echo ============================================================
echo   Node3 图分析平台：Neo4j 7687 + 平台 8503
echo   图谱来源：Node1 任务写入；本平台只读
echo ============================================================
echo.

REM ---------- 1) Neo4j：7687 未监听则启动 ----------
netstat -ano | findstr ":7687" | findstr "LISTENING" >nul
if errorlevel 1 (
    echo [1/3] 启动 Neo4j ...
    if not exist "%NEO4J_START%" (
        echo [错误] 找不到 Neo4j 启动脚本：%NEO4J_START%
        pause
        exit /b 1
    )
    start "Neo4j 5.26.33 - 不要关闭此窗口" cmd /c "%NEO4J_START%"
) else (
    echo [1/3] Neo4j 已在运行 ^(7687^)，跳过启动
)

REM ---------- 2) 等 7687 就绪 ----------
echo [2/3] 等待 Neo4j 7687 就绪 ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "for ($i=0; $i -lt 60; $i++) { if (Test-NetConnection -ComputerName 127.0.0.1 -Port 7687 -InformationLevel Quiet -WarningAction SilentlyContinue) { exit 0 }; Start-Sleep -Seconds 2 }; exit 1"
if errorlevel 1 (
    echo [错误] Neo4j 120 秒内未就绪，请查看 Neo4j 窗口里的日志。
    pause
    exit /b 1
)

REM ---------- 3) 平台：8503 未监听则启动 ----------
netstat -ano | findstr ":8503" | findstr "LISTENING" >nul
if errorlevel 1 (
    echo [3/3] 启动平台 %URL% ...
    if not exist "%PLATFORM_DIR%\app.py" (
        echo [错误] 找不到平台入口：%PLATFORM_DIR%\app.py
        pause
        exit /b 1
    )
    start "Node3 图分析平台 8503 - 不要关闭此窗口" cmd /c call "%PLATFORM_DIR%\start_platform.bat"
    ping -n 9 127.0.0.1 >nul
) else (
    echo [3/3] 平台已在运行 ^(8503^)，跳过启动
)

REM ---------- 4) 打开浏览器 ----------
start "" "%URL%"
echo.
echo 已就绪：%URL%
echo 关闭本窗口不影响服务；要停止请运行 stop_all.bat
ping -n 6 127.0.0.1 >nul
endlocal
