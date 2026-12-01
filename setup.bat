@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================
echo   AquaMonitor - Initial Setup (Windows)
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
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo [INFO] Created .env from .env.example. Please review credentials in .env if needed.
    ) else (
        echo [ERROR] Neither .env nor .env.example was found in %cd%.
        exit /b 1
    )
) else (
    echo [INFO] Existing .env found. Preserving current configuration.
)

echo [INFO] Building and starting AquaMonitor containers (waiting for healthy state)...
docker compose up -d --build --wait
if errorlevel 1 (
    echo [ERROR] Failed to build or start Docker Compose services.
    exit /b 1
)

echo [INFO] Running idempotent baseline database seed...
docker compose exec -T backend python -m scripts.seed
if errorlevel 1 (
    echo [ERROR] Baseline seeding failed. Check backend logs with: docker compose logs backend
    exit /b 1
)

echo.
echo [SUCCESS] AquaMonitor setup complete!
echo   Frontend:   http://localhost:3003
echo   Backend:    http://localhost:8001/api/health
echo   API Docs:   http://localhost:8001/api/docs
echo   PostgreSQL: localhost:5433 (internal db:5432)
echo.
echo [NEXT STEP] To load the 5 water-treatment CSV datasets on a fresh database:
echo   1. Open http://localhost:3003 in your browser.
echo   2. Switch to the "Data Pipeline" tab.
echo   3. Click "Execute Pipeline Run" (or POST http://localhost:8001/api/pipeline/run).
endlocal
