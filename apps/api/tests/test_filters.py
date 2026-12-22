"""Tests for Stage 1 requirement filter and POST /queries endpoint.

Owns verification of Indian geo and business_type validation;
must not make live network calls.
"""

import os
from collections.abc import Generator

import pytest
from app.core.config import settings
from app.filters.requirements import validate_requirement
from app.main import app
from app.store.db import get_db
from app.store.models import RequirementQuery
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session


def _pg_available() -> bool:
    return os.environ.get("RUN_PG_TESTS") == "1"


@pytest.fixture()
def pg_session() -> Generator[Session, None, None]:
    """Provide a PostgreSQL session for API tests and clean requirement_query rows."""
    if not _pg_available():
        pytest.skip("Set RUN_PG_TESTS=1 with a running PostgreSQL 16 database")
    engine = create_engine(settings.database_url)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE requirement_query RESTART IDENTITY CASCADE"))
    with Session(engine) as session:
        yield session
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE requirement_query RESTART IDENTITY CASCADE"))
    engine.dispose()


def test_validate_requirement_normalizes_city_and_state() -> None:
    """validate_requirement accepts city, state, or 'city, state' and normalizes them."""
    assert validate_requirement("pune", "CA_FIRM") == ("Pune, Maharashtra", "ca_firm")
    assert validate_requirement("Pune, Maharashtra", "ca_firm") == ("Pune, Maharashtra", "ca_firm")
    assert validate_requirement("Karnataka", "dental_clinic") == ("Karnataka", "dental_clinic")


def test_post_queries_creates_requirement_query(pg_session: Session) -> None:
    """POST /queries with valid geo and business_type persists a requirement_query row."""
    app.dependency_overrides[get_db] = lambda: pg_session
    try:
        client = TestClient(app)
        resp = client.post("/queries", json={"geo": "Pune", "business_type": "ca_firm"})
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 201
    body = resp.json()
    assert body["geo"] == "Pune, Maharashtra"
    assert body["business_type"] == "ca_firm"
    saved = pg_session.scalar(select(RequirementQuery).where(RequirementQuery.id == body["id"]))
    assert saved is not None


@pytest.mark.parametrize(
    ("geo", "business_type"),
    [
        ("London, UK", "ca_firm"),
        ("Pune, Karnataka", "ca_firm"),
        ("Pune", "casino"),
    ],
)
def test_post_queries_invalid_input_returns_422(
    pg_session: Session, geo: str, business_type: str
) -> None:
    """POST /queries returns 422 with a clear message on invalid geo or business_type."""
    app.dependency_overrides[get_db] = lambda: pg_session
    try:
        client = TestClient(app)
        resp = client.post("/queries", json={"geo": geo, "business_type": business_type})
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 422
    assert "Unsupported" in resp.json()["detail"]
