@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo   AquaMonitor - Stopping Services
echo ============================================

where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker CLI not found.
    exit /b 1
)

docker info >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker Engine is not running.
    exit /b 1
)

docker compose down
if errorlevel 1 (
    echo [ERROR] Failed to stop AquaMonitor containers cleanly.
    exit /b 1
)

echo [SUCCESS] AquaMonitor containers stopped. Persistent database volume (aquamonitor_pgdata) was preserved.
endlocal
