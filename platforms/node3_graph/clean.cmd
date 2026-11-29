@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Node3 Graph Platform - Clean Data
color 0B

rem ============================================================
rem  Clean before a demo: wipe all Neo4j graph data + exports/
rem  Usage:  cd D:\jlzx_node3\platforms\node3_graph
rem          clean.cmd          (asks for confirmation)
rem          clean.cmd /y       (no confirmation)
rem ============================================================

set "PLATFORM_DIR=D:\jlzx_node3\platforms\node3_graph"
set "PYTHON=D:\Python314\python.exe"
set "NEO4J_START=E:\neo4j\start-neo4j.bat"
cd /d "%PLATFORM_DIR%" 2>nul

echo.
echo  Node3 Graph Platform - Clean Data
echo  ---------------------------------
echo   Deletes : all Neo4j graph data + generated files in exports/
echo   Keeps   : code, config, credentials, Neo4j installation
echo.

if /i "%~1"=="/y" goto :proceed
set /p "_ans=  Continue? [y/N]: "
if /i not "%_ans%"=="y" goto :cancelled
echo.

:proceed
call :port_open 7687
if errorlevel 1 (
    echo  [1/3] Neo4j not running - starting it ...
    start "Neo4j 7687 - keep this window open" cmd /c call "%NEO4J_START%"
    call :wait_port 7687 120
    if errorlevel 1 goto :fail_neo4j
) else (
    echo  [1/3] Neo4j is running
)

echo  [2/3] Cleaning graph data and exports ...
"%PYTHON%" clean_data.py
if errorlevel 1 goto :fail_clean

echo  [3/3] Done.
echo.
echo  Next: run.cmd   (start services for the demo)
exit /b 0

:cancelled
echo  Cancelled - nothing was deleted.
exit /b 0

:fail_neo4j
echo.
echo  [ERROR] Neo4j was not ready within 120 s. Check the Neo4j window.
exit /b 1

:fail_clean
echo.
echo  [ERROR] Clean failed. See messages above.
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
