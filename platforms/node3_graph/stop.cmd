@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Node3 Graph Platform - Stop
color 0B

rem ============================================================
rem  Stop Node3 platform, Neo4j Browser and Neo4j
rem  Usage:  cd D:\jlzx_node3\platforms\node3_graph
rem          stop.cmd
rem ============================================================

echo.
echo  Stopping Node3 services ...
echo.

for %%p in (8503 7474 7475 7687) do (
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%%p" ^| findstr "LISTENING"') do (
        echo   port %%p : stopping PID %%a
        taskkill /PID %%a /F >nul 2>&1
    )
)

echo.
echo  Done. Ports 8503 / 7474 / 7475 / 7687 are stopped.
exit /b 0
