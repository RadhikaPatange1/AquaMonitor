# AquaMonitor — Water Treatment Process Monitoring & Quality Intelligence Platform

## Phase 01 Architecture

AquaMonitor runs as a 3-service Docker Compose stack:

| Service | Technology | Internal Port | Host Port | Notes |
|---|---|---:|---:|---|
| `frontend` | Next.js 16 (App Router, TypeScript, Tailwind CSS) | `3000` | `3003` | Same-origin `/api/*` proxy to `http://backend:8000` |
| `backend` | Python 3.12 + FastAPI + SQLAlchemy + Alembic | `8000` | `8001` | Connects to PostgreSQL at `db:5432` |
| `db` | PostgreSQL (`postgres:16.4-alpine`) | `5432` | `5433` | Persistent named volume `aquamonitor_pgdata` |

## Quick Start (Windows)

1. Copy `.env.example` to `.env` and set a strong `POSTGRES_PASSWORD`.
2. Run `setup.bat` (or `docker compose up -d --build`).
3. Access:
   - **Frontend**: `http://localhost:3003`
   - **Backend Health**: `http://localhost:8001/api/health`
   - **Database Health**: `http://localhost:8001/api/health/database`
   - **API Docs**: `http://localhost:8001/api/docs`
   - **PostgreSQL (host)**: `localhost:5433`

Use `start.bat` to start existing services, `stop.bat` to stop containers without deleting data, and `reset-demo-data.bat` (requires `RESET` confirmation) to wipe and re-seed the database.

---

## pgAdmin 4 Database Demonstration (Optional `tools` Profile)

pgAdmin 4 is configured as an optional service under the `tools` Docker Compose profile, bound strictly to `127.0.0.1:5050`.

### 1. Start the Main Application
```powershell
docker compose up -d
```

### 2. Start pgAdmin (with `tools` Profile)
```powershell
docker compose --profile tools up -d pgadmin
```

### 3. Open & Log In to pgAdmin
- **URL**: `http://localhost:5050`
- **Email**: Value of `PGADMIN_DEFAULT_EMAIL` in `.env` (default `admin@aquamonitor.org`)
- **Password**: Value of `PGADMIN_DEFAULT_PASSWORD` in `.env`

### 4. Connect to AquaMonitor PostgreSQL
- `pgadmin/servers.json` automatically registers **AquaMonitor PostgreSQL**:
  - **Host**: `db`
  - **Port**: `5432`
  - **Maintenance Database**: `aquamonitor`
  - **Username**: `aquamonitor_user` (or `POSTGRES_USER` from `.env`)
- When prompted, enter `POSTGRES_PASSWORD` from `.env` (passwords are never committed in `pgadmin/servers.json`).

### 5. Browse Tables & Execute SQL Queries
1. Expand **Servers → AquaMonitor → AquaMonitor PostgreSQL → Databases → aquamonitor → Schemas → public → Tables**.
2. Right-click a table (e.g., `plant_facilities` or `system_metadata`) → **View/Edit Data → All Rows**.
3. To run SQL queries, right-click `aquamonitor` → **Query Tool**, paste queries from `docs/jury_database_queries.sql`, and press **Execute (F5)**.

### 6. Stop pgAdmin Without Stopping the Main Application
```powershell
docker compose --profile tools stop pgadmin
```

---

## Synthetic Datasets & Validation

- Generate datasets (seed `42`): `python datasets/generate_datasets.py`
- Validate datasets: `python datasets/validate_datasets.py`
- Reports are written to `datasets/reports/validation_report.json` and `datasets/reports/validation_summary.md`.

---

## Portability & Transfer to Another Windows Laptop

A **Docker image does not contain your persistent PostgreSQL volume** (`aquamonitor_pgdata`). Transferring AquaMonitor to a jury/evaluation laptop involves three distinct layers:

### 1. Application Code Transfer
- Copy the project repository (excluding `.env`, `node_modules`, `.next`, `__pycache__`).
- On the target laptop, copy `.env.example` to `.env` and set local credentials.
- Run `alembic upgrade head` (automatic on backend container startup) and `docker compose exec backend python -m scripts.seed`.

### 2. Docker Image Transfer (Offline / Air-gapped)
```powershell
# Export images on source laptop
docker save -o aquamonitor-images.tar aquamonitor-frontend:latest aquamonitor-backend:latest postgres:16.4-alpine

# Import images on target laptop
docker load -i aquamonitor-images.tar
```

### 3. Database Data Transfer (`pg_dump` / `pg_restore`)
```powershell
# Backup from running db container (custom format)
docker compose exec -T db pg_dump -U aquamonitor_user -d aquamonitor -Fc > aquamonitor_backup.dump

# Restore into target db container
Get-Content -Raw aquamonitor_backup.dump | docker compose exec -T db pg_restore -U aquamonitor_user -d aquamonitor --clean --if-exists
```
*(In PowerShell, for binary `pg_dump`/`pg_restore`, `cmd /c "docker compose exec -T db pg_dump -U aquamonitor_user -d aquamonitor -Fc > aquamonitor_backup.dump"` and `cmd /c "docker compose exec -T db pg_restore -U aquamonitor_user -d aquamonitor --clean --if-exists < aquamonitor_backup.dump"` avoid UTF-16 encoding issues.)*
