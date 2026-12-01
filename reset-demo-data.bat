@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   WARNING: DESTRUCTIVE OPERATION - RESET AQUAMONITOR DATA
echo ============================================================
echo This will permanently DELETE the persistent PostgreSQL volume
echo (aquamonitor_pgdata), recreate the database schema via Alembic,
echo and re-run the baseline seed script.
echo.
set /p CONFIRM="Type RESET to confirm destructive reset: "
if /i not "%CONFIRM%"=="RESET" (
    echo [CANCELLED] Reset aborted. No data was deleted.
    exit /b 0
)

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

echo [INFO] Stopping containers and removing aquamonitor_pgdata volume...
docker compose down -v
if errorlevel 1 (
    echo [ERROR] Failed during docker compose down -v.
    exit /b 1
)

echo [INFO] Starting services and applying Alembic migrations...
docker compose up -d --build
if errorlevel 1 (
    echo [ERROR] Failed to start services after reset.
    exit /b 1
)

echo [INFO] Waiting for backend health before seeding...
timeout /t 8 /nobreak >nul
docker compose exec -T backend python -m scripts.seed
if errorlevel 1 (
    echo [WARN] Seeding did not complete immediately; retry: docker compose exec backend python -m scripts.seed
    exit /b 1
)

echo [SUCCESS] Demo database reset, migrated, and seeded.
endlocal
