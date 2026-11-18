@echo off
setlocal
title Drone Airspace - Database / Backend Launcher

echo ==========================================
echo   Drone Airspace Management System
echo   Database + backend launcher
echo ==========================================
echo.
echo NOTE: ASCII-only on purpose. cmd.exe may mis-parse UTF-8 batch files.

cd /d "%~dp0"
if errorlevel 1 (
    echo [ERROR] Cannot enter the project directory.
    pause
    exit /b 1
)

where docker >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Docker not found. Install Docker Desktop first.
    pause
    exit /b 1
)

echo [1/2] Starting postgis + backend (first run builds the image) ...
docker compose up -d
if errorlevel 1 (
    echo [ERROR] docker compose up failed. Is Docker Desktop running?
    pause
    exit /b 1
)

echo.
echo [2/2] Current containers:
docker compose ps
echo.
echo Backend API : http://127.0.0.1:8000/api/
echo Database    : localhost:5432 / work_db / gaussdb / dev_pass
echo.
echo First run only, run these in the project root:
echo   docker compose exec backend python manage.py migrate
echo   docker compose exec backend python manage.py seed_demo
echo   docker compose exec backend python manage.py seed_reference
echo.
echo Then start the frontend: double-click start-frontend.bat
echo.
pause
