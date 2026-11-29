@echo off
setlocal
title Drone Airspace - Frontend Background Stopper

cd /d "%~dp0"
if errorlevel 1 (
    echo [ERROR] Cannot enter project directory.
    pause
    exit /b 1
)

echo Stopping background Vite (if any) ...
call powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0frontend-bg.ps1" -Action stop
if errorlevel 1 (
    echo [ERROR] Stop failed. Check frontend\.vite-bg.err.log
    pause
    exit /b 1
)

echo Done. Background Vite is stopped.
pause
