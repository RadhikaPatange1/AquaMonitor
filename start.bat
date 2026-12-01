@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo   AquaMonitor - Starting Services
echo ============================================

where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker CLI not found. Please install Docker Desktop for Windows.
    exit /b 1
)

docker info >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker Engine is not running. Please start Docker Desktop and try again.
    exit /b 1
)

if not exist ".env" (
    echo [ERROR] .env file not found. Run setup.bat first or copy .env.example to .env.
    exit /b 1
)

docker compose up -d
if errorlevel 1 (
    echo [ERROR] Failed to start AquaMonitor containers.
    exit /b 1
)

echo.
echo [SUCCESS] AquaMonitor is running!
echo   Frontend:   http://localhost:3003
echo   Backend:    http://localhost:8001/api/health
echo   DB Health:  http://localhost:8001/api/health/database
echo   PostgreSQL: localhost:5433 (internal db:5432)
endlocal
