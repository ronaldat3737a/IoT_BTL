import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers import health


@pytest.fixture
def client():
    return TestClient(app)


def test_health_ok_when_database_is_reachable(client, monkeypatch):
    monkeypatch.setattr(health, "database_is_reachable", lambda: True)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_reports_unavailable_database_without_leaking_url(client):
    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}
    assert "test_password" not in response.text


def test_cors_allows_only_configured_origin(client):
    def preflight(origin):
        return client.options(
            "/api/health",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )

    assert preflight("http://localhost:5173").headers["access-control-allow-origin"] == (
        "http://localhost:5173"
    )
    assert "access-control-allow-origin" not in preflight("http://evil.example").headers
