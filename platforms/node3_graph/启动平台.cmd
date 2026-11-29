@echo off
chcp 65001 >nul
setlocal EnableExtensions
title 警链智析 · Node3 图分析平台
color 0B
cls

echo.
echo   ================================================================
echo      警链智析 · 图分析平台                          Node3
echo      Neo4j 图数据库  ·  六个预设查询  ·  证据导出（只读）
echo   ================================================================
echo.

set "PLATFORM_DIR=D:\jlzx_node3\platforms\node3_graph"
set "PYTHON=D:\Python314\python.exe"
set "NEO4J_START=E:\neo4j\start-neo4j.bat"
set "BROWSER_DIR=E:\neo4j\neo4j-community-5.26.33\web\browser"
set "PLATFORM_URL=http://127.0.0.1:8503"
cd /d "%PLATFORM_DIR%" 2>nul

call :port_open 7687
if errorlevel 1 (
    echo   [1/5] 正在启动 Neo4j 图数据库 ...
    start "Neo4j 图数据库 7687 - 请勿关闭" cmd /c call "%NEO4J_START%"
) else (
    echo   [1/5] Neo4j 已在运行，跳过
)

call :port_open 7474
if errorlevel 1 (
    echo   [2/5] 正在启动 Neo4j Browser 界面 ...
    start /min "Neo4j Browser 7474 - 请勿关闭" ""%PYTHON%"" -m http.server 7474 --bind 0.0.0.0 --directory "%BROWSER_DIR%"
) else (
    echo   [2/5] Neo4j Browser 已在运行，跳过
)

echo   [3/5] 等待图数据库就绪（首次约 10-20 秒）...
call :wait_port 7687 120
if errorlevel 1 (
    echo.
    echo   [失败] Neo4j 120 秒内未就绪，请查看 Neo4j 窗口日志。
    pause >nul
    exit /b 1
)
call :wait_port 7475 60 >nul
call :wait_port 7474 30 >nul

call :port_open 8503
if errorlevel 1 (
    echo   [4/5] 正在启动图分析平台 ...
    start "Node3 图分析平台 8503 - 请勿关闭" cmd /c "%PYTHON%" -m streamlit run app.py --server.port 8503 --server.address 0.0.0.0 --server.headless true
) else (
    echo   [4/5] 图分析平台已在运行，跳过
)

echo   [5/5] 等待平台就绪 ...
call :wait_http 8503 90
if errorlevel 1 (
    echo.
    echo   [失败] 平台 90 秒内未就绪，请查看平台窗口日志。
    pause >nul
    exit /b 1
)

echo.
echo   ----------------------------------------------------------------
echo    平台地址    : %PLATFORM_URL%
echo    Neo4j 界面  : http://127.0.0.1:7474      ^(账号 neo4j^)
echo    Bolt 图库   : bolt://127.0.0.1:7687
echo    Node1 访问  : http://192.168.0.198:8503
echo   ----------------------------------------------------------------
echo    演示期间：Neo4j 与平台两个窗口请勿关闭。
echo    按任意键关闭本启动窗口（服务继续运行）。
start "" "%PLATFORM_URL%"
pause >nul
exit /b 0

:port_open
netstat -ano | findstr ":%~1" | findstr "LISTENING" >nul
exit /b %errorlevel%

:wait_port
set "_count=0"
:wait_port_loop
call :port_open %~1
if not errorlevel 1 exit /b 0
set /a _count+=1
if %_count% geq %~2 exit /b 1
ping -n 2 127.0.0.1 >nul
goto :wait_port_loop

:wait_http
set "_count=0"
:wait_http_loop
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { [void](Invoke-WebRequest -Uri 'http://127.0.0.1:%~1/' -TimeoutSec 3 -UseBasicParsing); exit 0 } catch { exit 1 }"
if not errorlevel 1 exit /b 0
set /a _count+=1
if %_count% geq %~2 exit /b 1
ping -n 2 127.0.0.1 >nul
goto :wait_http_loop
