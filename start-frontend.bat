@echo off
setlocal
title Drone Airspace - Frontend Launcher

echo ==========================================
echo   Drone Airspace Management System
echo   Frontend launcher / Vite dev server
echo ==========================================
echo.
echo NOTE: ASCII-only on purpose. cmd.exe mis-parses UTF-8 batch files
echo       and would chop commands into fragments such as 'ho' or 'ompose'.
echo.

cd /d "%~dp0frontend"
if errorlevel 1 (
    echo [ERROR] Cannot find the frontend directory.
    echo Expected: %~dp0frontend
    pause
    exit /b 1
)

where npm.cmd >nul 2>nul
if errorlevel 1 (
    echo [ERROR] npm not found. Install Node.js 20.19 or newer first.
    echo Download: https://nodejs.org/
    pause
    exit /b 1
)

if not exist "node_modules\vite" (
    echo [1/2] Installing dependencies with npm install ...
    call npm install
    if errorlevel 1 (
        echo [ERROR] npm install failed. Check Node.js version and network.
        pause
        exit /b 1
    )
)

echo [2/2] Starting Vite at http://127.0.0.1:5173/
echo.
echo Backend must also be running at http://127.0.0.1:8000/api/
echo If it is not, run this in the project root: docker compose up -d
echo.
echo The browser opens automatically. Close this window to stop the server.
echo Set WB_NO_BROWSER=1 to start without opening a browser.
echo.

if "%WB_NO_BROWSER%"=="1" (
    echo Headless mode: browser will not be opened.
    call npm run dev
) else (
    call npm start
)
echo.
echo Vite has stopped. Press any key to close this window.
pause >nul
