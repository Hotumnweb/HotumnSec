@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Node3 Graph Platform - Launcher
color 0B

rem ============================================================
rem  Node3 Graph Platform launcher
rem  Usage:  cd D:\jlzx_node3\platforms\node3_graph
rem          run.cmd
rem ============================================================

set "PLATFORM_DIR=D:\jlzx_node3\platforms\node3_graph"
set "PYTHON=D:\Python314\python.exe"
set "NEO4J_START=E:\neo4j\start-neo4j.bat"
set "BROWSER_DIR=E:\neo4j\neo4j-community-5.26.33\web\browser"
set "PLATFORM_URL=http://127.0.0.1:8503"
set "NEO4J_URL=http://127.0.0.1:7474"
set "LAN_IP=127.0.0.1"
for /f "delims=" %%i in ('powershell -NoProfile -ExecutionPolicy Bypass -File "%PLATFORM_DIR%\lan_ip.ps1"') do set "LAN_IP=%%i"
cd /d "%PLATFORM_DIR%" 2>nul

echo.
echo  Node3 Graph Platform
echo  --------------------
echo   Neo4j ..... 7474 UI / 7475 HTTP / 7687 bolt
echo   Platform .. 8503
echo.

call :port_open 7687
if errorlevel 1 (
    echo  [1/5] Neo4j ......... starting
    start "Neo4j 7687 - keep this window open" cmd /c call "%NEO4J_START%"
) else (
    echo  [1/5] Neo4j ......... already running
)

call :port_open 7474
if errorlevel 1 (
    echo  [2/5] Neo4j Browser .. starting on 7474
    start /min "Neo4j Browser 7474 - keep this window open" ""%PYTHON%"" -m http.server 7474 --bind 0.0.0.0 --directory "%BROWSER_DIR%"
) else (
    echo  [2/5] Neo4j Browser .. already running
)

echo  [3/5] Waiting for Neo4j (first start takes 10-20 s) ...
call :wait_port 7687 120
if errorlevel 1 goto :fail_neo4j

call :port_open 8503
if errorlevel 1 (
    echo  [4/5] Platform ....... starting
    start "Node3 Platform 8503 - keep this window open" cmd /c "%PYTHON%" -m streamlit run app.py --server.port 8503 --server.address 0.0.0.0 --server.headless true
) else (
    echo  [4/5] Platform ....... already running
)

echo  [5/5] Waiting for platform ...
call :wait_http 8503 90
if errorlevel 1 goto :fail_platform

echo  [6/6] Internal LAN check (routes / Node1 / Node2 / share)
powershell -NoProfile -ExecutionPolicy Bypass -File "%PLATFORM_DIR%\check_internal.ps1"

echo.
echo  ------------------------------------------------------------
echo   Platform   : %PLATFORM_URL%
echo   Neo4j UI   : %NEO4J_URL%   (user: neo4j)
echo   Bolt       : bolt://127.0.0.1:7687
echo   LAN        : http://%LAN_IP%:8503
echo   LAN Bolt   : bolt://%LAN_IP%:7687
echo   LAN Neo4j  : http://%LAN_IP%:7474
echo  ------------------------------------------------------------
echo   Ready. Open the pages manually in your browser:
echo     Platform : %PLATFORM_URL%
echo     Neo4j UI : %NEO4J_URL%
echo.
echo   Neo4j Browser login:
echo     Protocol : bolt://
echo     URL      : 127.0.0.1:7687
echo     User     : neo4j
echo     Password : see platforms\node3_graph\config.json
echo   Shortcut that prefills the form:
echo     %NEO4J_URL%/?connectURL=bolt://127.0.0.1:7687
echo.
echo   Keep the Neo4j and Platform windows open.
echo   To stop: press Ctrl+C in the Neo4j window and the Platform window.
echo.
exit /b 0

:fail_neo4j
echo.
echo  [ERROR] Neo4j was not ready within 120 s. Check the Neo4j window.
exit /b 1

:fail_platform
echo.
echo  [ERROR] Platform was not ready within 90 s. Check the Platform window.
exit /b 1

:port_open
netstat -ano | findstr ":%~1" | findstr "LISTENING" >nul
exit /b %errorlevel%

:wait_port
set "_n=0"
:wait_port_loop
call :port_open %~1
if not errorlevel 1 exit /b 0
set /a _n+=1
if %_n% geq %~2 exit /b 1
ping -n 2 127.0.0.1 >nul
goto :wait_port_loop

:wait_http
set "_n=0"
:wait_http_loop
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{[void](Invoke-WebRequest -Uri 'http://127.0.0.1:%~1/' -TimeoutSec 3 -UseBasicParsing);exit 0}catch{exit 1}"
if not errorlevel 1 exit /b 0
set /a _n+=1
if %_n% geq %~2 exit /b 1
ping -n 2 127.0.0.1 >nul
goto :wait_http_loop