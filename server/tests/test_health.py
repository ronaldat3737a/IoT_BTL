from sqlalchemy import create_engine

from app import database
from app.routers import health


def test_health_ok_when_database_is_reachable(anonymous_client):
    response = anonymous_client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "mqtt": "disabled"}


def test_health_reports_unavailable_database(anonymous_client, monkeypatch):
    monkeypatch.setattr(health, "database_is_reachable", lambda: False)

    response = anonymous_client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable", "mqtt": "disabled"}


def test_database_error_log_does_not_leak_connection_string(monkeypatch, caplog):
    unreachable = create_engine(
        "postgresql+psycopg://user:secret-password-value@127.0.0.1:1/db",
        connect_args={"connect_timeout": 1},
    )
    monkeypatch.setattr(database, "get_engine", lambda: unreachable)

    assert database.database_is_reachable() is False
    assert "secret-password-value" not in caplog.text


def test_cors_allows_only_configured_origin(anonymous_client):
    def preflight(origin):
        return anonymous_client.options(
            "/api/health",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )

    assert preflight("http://localhost:5173").headers["access-control-allow-origin"] == (
        "http://localhost:5173"
    )
    assert "access-control-allow-origin" not in preflight("http://evil.example").headers
