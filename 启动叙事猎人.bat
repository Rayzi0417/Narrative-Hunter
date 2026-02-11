@echo off
chcp 65001 >nul
title 叙事猎人 Narrative Hunter
echo.
echo ========================================
echo   叙事猎人 Narrative Hunter
echo ========================================
echo.
echo   [1] 启动 Streamlit 界面
echo   [2] 启动 后台监听服务 (每5分钟扫描)
echo   [3] 同时启动 界面 + 后台监听
echo   [4] 运行完整每日分析
echo.

cd /d "%~dp0"

set /p choice="请选择 (1-4, 默认1): "
if "%choice%"=="" set choice=1

if "%choice%"=="1" (
    start "" http://localhost:8501
    streamlit run src/streamlit_app.py --server.port 8501
)

if "%choice%"=="2" (
    echo 启动后台监听服务...
    D:\Anaconda\python.exe src/background_monitor.py --interval 5
)

if "%choice%"=="3" (
    echo 启动后台监听服务...
    start "叙事猎人-后台监听" D:\Anaconda\python.exe src/background_monitor.py --interval 5
    timeout /t 3 >nul
    echo 启动Streamlit界面...
    start "" http://localhost:8501
    streamlit run src/streamlit_app.py --server.port 8501
)

if "%choice%"=="4" (
    echo 运行完整每日分析...
    D:\Anaconda\python.exe src/daily_runner.py --mode all --no-llm
)

pause
