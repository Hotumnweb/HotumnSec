@echo off
chcp 65001 >nul
setlocal EnableExtensions
title 停止 Node3 图分析平台
color 0B
cls

echo.
echo   ================================================================
echo      停止 Node3 图分析平台 / Neo4j / Neo4j Browser
echo   ================================================================
echo.

for %%p in (8503 7474 7475 7687) do (
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%%p" ^| findstr "LISTENING"') do (
        echo   停止端口 %%p 的进程 PID=%%a
        taskkill /PID %%a /F >nul 2>&1
    )
)

echo.
echo   已停止：平台 8503 · Neo4j Browser 7474 · Neo4j HTTP 7475 · Neo4j Bolt 7687
echo   按任意键关闭本窗口。
pause >nul
exit /b 0
