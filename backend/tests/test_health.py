from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.database.session import get_db
from app.main import app


class _HealthySession:
    def execute(self, *_args, **_kwargs):
        return 1


class _BrokenSession:
    def execute(self, *_args, **_kwargs):
        raise SQLAlchemyError("simulated connection failure")


def test_api_health_ok() -> None:
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "AquaMonitor API"
    assert "timestamp" in data
    assert "password" not in str(data).lower()


def test_database_health_ok() -> None:
    def override_get_db():
        yield _HealthySession()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        response = client.get("/api/health/database")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["connected"] is True
        assert data["latency_ms"] is not None
    finally:
        app.dependency_overrides.clear()


def test_database_health_error_does_not_leak_credentials() -> None:
    def override_get_db():
        yield _BrokenSession()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        response = client.get("/api/health/database")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "error"
        assert data["connected"] is False
        assert "password" not in response.text.lower()
        assert "postgresql://" not in response.text.lower()
    finally:
        app.dependency_overrides.clear()
