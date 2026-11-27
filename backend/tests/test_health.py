from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from main import app


def test_root_endpoint() -> None:
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"
        assert data["health"] == "/api/health"


def test_health_endpoint_healthy() -> None:
    with patch(
        "routers.health.check_database_connection",
        new=AsyncMock(return_value=(True, "12.3.2-MariaDB")),
    ):
        with TestClient(app) as client:
            response = client.get("/api/health")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
            assert data["database"]["connected"] is True


def test_health_endpoint_degraded() -> None:
    with patch(
        "routers.health.check_database_connection",
        new=AsyncMock(return_value=(False, "Connection refused")),
    ):
        with TestClient(app) as client:
            response = client.get("/api/health")
            assert response.status_code == 503
            data = response.json()
            assert data["status"] == "degraded"
            assert data["database"]["connected"] is False

