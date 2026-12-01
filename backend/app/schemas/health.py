from datetime import datetime
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    timestamp: datetime


class DatabaseHealthResponse(BaseModel):
    status: str
    database: str
    connected: bool
    latency_ms: float | None = None
    detail: str | None = None
    timestamp: datetime
