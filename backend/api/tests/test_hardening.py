"""Security headers, interactive docs gating and request-id handling."""

import importlib

import pytest
from fastapi.testclient import TestClient


def test_responses_carry_security_headers(client: TestClient) -> None:
    response = client.get("/health")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert "max-age=" in response.headers["strict-transport-security"]
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_errors_carry_security_headers_too(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    ("environment", "override", "expected"),
    [
        ("development", None, 200),
        ("production", None, 404),
        ("production", True, 200),
        ("development", False, 404),
    ],
)
def test_interactive_docs_follow_the_environment(
    monkeypatch, environment: str, override: bool | None, expected: int
) -> None:
    import app.main as main
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "environment", environment)
    monkeypatch.setattr(settings, "api_docs_enabled", override)
    reloaded = importlib.reload(main)
    try:
        client = TestClient(reloaded.app)
        assert client.get("/openapi.json").status_code == expected
        assert client.get("/docs").status_code == expected
    finally:
        monkeypatch.undo()
        importlib.reload(main)
