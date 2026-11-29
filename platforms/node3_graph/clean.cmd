@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Node3 Graph Platform - Clean Data
color 0B

rem ============================================================
rem  Clean before a demo: wipe Neo4j graph data + exports/
rem  This script only cleans. It does not start any service.
rem  Usage:  cd D:\jlzx_node3\platforms\node3_graph
rem          clean.cmd          (asks for confirmation)
rem          clean.cmd /y       (no confirmation)
rem ============================================================

set "PLATFORM_DIR=D:\jlzx_node3\platforms\node3_graph"
set "PYTHON=D:\Python314\python.exe"
cd /d "%PLATFORM_DIR%" 2>nul

echo.
echo  Node3 Graph Platform - Clean Data
echo  ---------------------------------
echo   Deletes : Neo4j graph data + generated files in exports/
echo   Keeps   : code, config, credentials, Neo4j installation
echo   Note    : if Neo4j is not running, graph clean is skipped.
echo.

if /i "%~1"=="/y" goto :proceed
set /p "_ans=  Continue? [y/N]: "
if /i not "%_ans%"=="y" goto :cancelled
echo.

:proceed
"%PYTHON%" clean_data.py
if errorlevel 1 goto :fail_clean
echo.
echo  Done.
exit /b 0

:cancelled
echo  Cancelled - nothing was deleted.
exit /b 0

:fail_clean
echo.
echo  [ERROR] Clean failed. See messages above.
exit /b 1
