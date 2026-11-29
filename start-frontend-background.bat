@echo off
setlocal
title Drone Airspace - Frontend Background Launcher

echo ==========================================
echo   Drone Airspace Management System
echo   Vite background launcher (detached)
echo ==========================================
echo.
echo Backend must run at http://127.0.0.1:8000/api/
echo If it is not running: docker compose up -d
echo.

cd /d "%~dp0"
if errorlevel 1 (
    echo [ERROR] Cannot enter project directory.
    pause
    exit /b 1
)

where npm.cmd >nul 2>nul
if errorlevel 1 (
    echo [ERROR] npm not found. Install Node.js 20.19 or newer.
    pause
    exit /b 1
)

if not exist "frontend\node_modules\vite" (
    echo [1/2] Installing frontend dependencies ...
    call npm install --prefix frontend
    if errorlevel 1 (
        echo [ERROR] npm install failed.
        pause
        exit /b 1
    )
)

echo [2/2] Starting Vite in background ...
call powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0frontend-bg.ps1" -Action start
if errorlevel 1 (
    echo [ERROR] Background start failed. See frontend\.vite-bg.err.log
    pause
    exit /b 1
)

echo.
echo URL      : http://127.0.0.1:5173/
echo PID file : frontend\.vite-bg.pid
echo Log file : frontend\.vite-bg.log
echo Stop it  : stop-frontend-background.bat
echo Closing this window will NOT stop Vite.
echo.
pause
