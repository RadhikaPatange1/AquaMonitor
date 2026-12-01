from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.health import DatabaseHealthResponse, HealthResponse
from app.services.health_service import check_database_health, get_api_health

router = APIRouter(prefix="/api/health", tags=["Health"])


@router.get("", response_model=HealthResponse)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Verify backend API availability."""
    return get_api_health(settings)


@router.get("/database", response_model=DatabaseHealthResponse)
def database_health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> JSONResponse | DatabaseHealthResponse:
    """Verify live PostgreSQL connectivity."""
    payload, status_code = check_database_health(db, settings)
    if status_code != 200:
        return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))
    return payload
