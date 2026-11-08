@echo off
chcp 65001 >nul
title 无人机空域系统 - 数据库启动助手

echo ==========================================
echo   无人机空域系统 - 数据库启动助手
echo ==========================================
echo.

echo [1/4] 正在进入项目目录...
cd /d C:\Users\17501\drone-airspace-system
if errorlevel 1 (
    echo [错误] 无法进入项目目录，请检查路径是否存在！
    pause
    exit /b
)

echo [2/4] 正在清理旧容器残留...
docker compose down >nul 2>&1

echo [3/4] 正在启动数据库 (drone_postgis)...
docker compose up -d

echo.
echo [4/4] 正在检查容器状态...
docker ps | findstr "drone_postgis"

echo.
echo ==========================================
echo   检查上方状态：
echo   如果看到 "Up" -> 数据库就绪！
echo   如果没看到 -> 稍等5秒后重试 docker compose up -d
echo ==========================================
echo.
echo 现在可以打开 DBeaver 连接 work_db 了！
echo (localhost:5432 / gaussdb / dev_pass)
echo.
pause