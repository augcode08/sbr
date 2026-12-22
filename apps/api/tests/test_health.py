"""Health endpoint tests for the SBR API.

Owns smoke verification of GET /health; must not make live network or database calls.
"""

from app.main import app
from fastapi.testclient import TestClient


def test_health_returns_ok() -> None:
    """GET /health returns HTTP 200 and {"status": "ok"}."""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
