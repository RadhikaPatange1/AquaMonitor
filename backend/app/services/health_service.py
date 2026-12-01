import time
from datetime import datetime, timezone
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.schemas.health import DatabaseHealthResponse, HealthResponse


def get_api_health(settings: Settings) -> HealthResponse:
    """Return service availability status without exposing sensitive config."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc),
    )


def check_database_health(db: Session, settings: Settings) -> tuple[DatabaseHealthResponse, int]:
    """Verify live PostgreSQL connectivity via SELECT 1."""
    start = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return (
            DatabaseHealthResponse(
                status="ok",
                database=settings.postgres_db,
                connected=True,
                latency_ms=latency_ms,
                detail="PostgreSQL connection verified",
                timestamp=datetime.now(timezone.utc),
            ),
            200,
        )
    except SQLAlchemyError:
        return (
            DatabaseHealthResponse(
                status="error",
                database=settings.postgres_db,
                connected=False,
                latency_ms=None,
                detail="Database connectivity check failed",
                timestamp=datetime.now(timezone.utc),
            ),
            503,
        )
