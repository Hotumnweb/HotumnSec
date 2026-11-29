@echo off
chcp 65001 >nul
title Node3 图分析平台 8503 - 不要关闭此窗口
cd /d "D:\jlzx_node3\platforms\node3_graph"
echo Node3 图分析平台 / 端口 8503 / 只读 Neo4j
echo 浏览器打开 http://127.0.0.1:8503
echo 关闭窗口即停止平台。
echo.
"D:\Python314\python.exe" -m streamlit run app.py --server.port 8503 --server.address 0.0.0.0 --server.headless true
echo.
echo 平台已退出（退出码 %ERRORLEVEL%）。
pause
