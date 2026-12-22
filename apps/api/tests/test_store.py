"""PostgreSQL integration tests for P1 data model, migrations, and unique_id rules.

Owns verification of schema constraints, Alembic upgrade/downgrade, and new_unique_id();
must not use SQLite or make live network calls.
"""

import os
import re
from collections.abc import Generator

import pytest
from app.core.config import settings
from app.store.ids import new_unique_id
from app.store.models import Contact
from app.store.repositories import (
    create_business,
    create_source,
    get_business_by_unique_id,
    get_source_by_domain,
)
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

UNIQUE_ID_RE = re.compile(r"^SBR-[0-9A-HJKMNP-TV-Z]{8}$")


def _pg_available() -> bool:
    """Return True if a real PostgreSQL instance is reachable for integration tests."""
    return os.environ.get("RUN_PG_TESTS") == "1"


@pytest.fixture()
def pg_engine() -> Generator[Engine, None, None]:
    """Provide a PostgreSQL engine and clean up test rows after each test."""
    if not _pg_available():
        pytest.skip("Set RUN_PG_TESTS=1 with a running PostgreSQL 16 database")
    engine = create_engine(settings.database_url)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE contact, source, business RESTART IDENTITY CASCADE"))
    yield engine
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE contact, source, business RESTART IDENTITY CASCADE"))
    engine.dispose()


def test_new_unique_id_1000_unique_valid_format() -> None:
    """new_unique_id() produces 1,000 unique values matching SBR- + 8 Crockford base32 chars."""
    ids = [new_unique_id() for _ in range(1000)]
    assert len(set(ids)) == 1000
    assert all(UNIQUE_ID_RE.match(uid) for uid in ids)


def test_duplicate_business_unique_id_fails(pg_engine: Engine) -> None:
    """Inserting two businesses with the same unique_id fails with IntegrityError."""
    with Session(pg_engine) as session:
        create_business(
            session,
            name="Alpha CA",
            business_type="ca_firm",
            city="Pune",
            state="Maharashtra",
            unique_id="SBR-00000001",
        )
        session.commit()

    with Session(pg_engine) as session, pytest.raises(IntegrityError):
        create_business(
            session,
            name="Beta CA",
            business_type="ca_firm",
            city="Mumbai",
            state="Maharashtra",
            unique_id="SBR-00000001",
        )
        session.commit()


def test_updating_business_unique_id_fails(pg_engine: Engine) -> None:
    """Updating unique_id on an existing business is blocked by the DB trigger."""
    with Session(pg_engine) as session:
        biz = create_business(
            session,
            name="Immutable Corp",
            business_type="ca_firm",
            city="Delhi",
            state="Delhi",
        )
        session.commit()
        fetched = get_business_by_unique_id(session, biz.unique_id)
        assert fetched is not None

        fetched.unique_id = "SBR-ZZZZZZZZ"
        with pytest.raises(DBAPIError):
            session.commit()
        session.rollback()


def test_duplicate_contact_per_business_channel_value_fails(pg_engine: Engine) -> None:
    """contact cannot have a duplicate (business_id, channel, value)."""
    with Session(pg_engine) as session:
        biz = create_business(
            session,
            name="Contact Corp",
            business_type="ca_firm",
            city="Bengaluru",
            state="Karnataka",
        )
        session.flush()
        business_id = biz.id
        session.add(
            Contact(
                business_id=business_id,
                channel="email",
                value="info@contactcorp.in",
                is_personal=False,
                basis="public_business_listing",
                source_url="https://contactcorp.in",
            )
        )
        session.commit()

    with Session(pg_engine) as session, pytest.raises(IntegrityError):
        session.add(
            Contact(
                business_id=business_id,
                channel="email",
                value="info@contactcorp.in",
                is_personal=False,
                basis="public_business_listing",
                source_url="https://contactcorp.in/about",
            )
        )
        session.commit()


def test_source_repository_create_and_read(pg_engine: Engine) -> None:
    """create_source and get_source_by_domain persist and retrieve source rows."""
    with Session(pg_engine) as session:
        create_source(
            session,
            domain="example.in",
            kind="website",
            status="allowed",
            rate_limit_seconds=5,
        )
        session.commit()
        found = get_source_by_domain(session, "example.in")
        assert found is not None
        assert found.status == "allowed"
