"""Tests for the P2 compliance module and check_fetch decision table.

Owns 100% test coverage of compliance/ using mocked HTTP, fake clocks, and PostgreSQL;
must not make any live network calls.
"""

import asyncio
import os
from collections.abc import Generator

import pytest
from app.compliance.basis import is_outreach_eligible, validate_basis
from app.compliance.gate import Decision, check_fetch
from app.compliance.rate_limit import DomainRateLimiter
from app.compliance.robots import RobotsCache
from app.compliance.source_registry import (
    SourcesConfig,
    check_domain_status,
    load_sources_config,
    sync_sources_to_db,
)
from app.compliance.suppression import add_suppression, hash_contact_value, is_suppressed
from app.core.config import settings
from app.store.models import Source, Suppression
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session


class FakeClock:
    """Deterministic monotonic clock for rate-limit and TTL tests."""

    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture()
def pg_session() -> Generator[Session, None, None]:
    """Provide a PostgreSQL session for source and suppression tests."""
    if os.environ.get("RUN_PG_TESTS") != "1":
        pytest.skip("Set RUN_PG_TESTS=1 with a running PostgreSQL 16 database")
    engine = create_engine(settings.database_url)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE source, suppression RESTART IDENTITY CASCADE"))
    with Session(engine) as session:
        yield session
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE source, suppression RESTART IDENTITY CASCADE"))
    engine.dispose()


@pytest.fixture()
def sources_cfg() -> SourcesConfig:
    """Load default sources configuration."""
    return load_sources_config()


# Decision table for check_fetch: one row per deny reason (+ allowed)
@pytest.mark.parametrize(
    ("url", "robots_body", "expected"),
    [
        # (url, robots.txt body, expected Decision)
        (
            "ftp://example.in/about",
            None,
            Decision(allowed=False, reason="invalid_url", domain="example.in"),
        ),
        (
            "https://www.linkedin.com/company/acme",
            None,
            Decision(allowed=False, reason="blocked_source", domain="www.linkedin.com"),
        ),
        (
            "https://unknown-directory.in/list",
            None,
            Decision(allowed=False, reason="unlisted_source", domain="unknown-directory.in"),
        ),
        (
            "https://example.in/private/data",
            "User-agent: *\nDisallow: /private\n",
            Decision(allowed=False, reason="robots_disallowed", domain="example.in"),
        ),
        (
            "https://example.in/services",
            "User-agent: *\nDisallow: /private\n",
            Decision(allowed=True, reason="allowed", domain="example.in"),
        ),
        (
            "https://example.in/public",
            None,
            Decision(allowed=True, reason="allowed", domain="example.in"),
        ),
    ],
)
def test_check_fetch_decision_table(
    sources_cfg: SourcesConfig,
    url: str,
    robots_body: str | None,
    expected: Decision,
) -> None:
    """Decision table verifying every allow and deny reason in check_fetch."""
    robots = RobotsCache(fetcher=lambda _u: robots_body)
    decision = check_fetch(url, sources=sources_cfg, robots=robots)
    assert decision == expected


def test_robots_cache_respects_24h_ttl() -> None:
    """RobotsCache reuses cached robots.txt for 24h and refetches after TTL expires."""
    clock = FakeClock()
    calls: list[str] = []

    def fake_fetch(robots_url: str) -> str:
        calls.append(robots_url)
        return "User-agent: *\nDisallow: /admin\n"

    cache = RobotsCache(fetcher=fake_fetch, clock=clock)
    assert cache.is_allowed("https://example.in/home") is True
    assert cache.is_allowed("https://example.in/admin") is False
    assert len(calls) == 1

    clock.advance(86399.0)
    assert cache.is_allowed("https://example.in/home") is True
    assert len(calls) == 1

    clock.advance(2.0)
    assert cache.is_allowed("https://example.in/home") is True
    assert len(calls) == 2


def test_rate_limiter_spaces_requests_by_five_seconds() -> None:
    """Two requests to the same domain are spaced at least 5 seconds apart."""
    clock = FakeClock(start=1000.0)
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.advance(seconds)

    limiter = DomainRateLimiter(min_interval_seconds=5.0, clock=clock, sleeper=fake_sleep)

    async def run() -> tuple[float, float, float]:
        w1 = await limiter.acquire("example.in")
        clock.advance(1.5)
        w2 = await limiter.acquire("example.in")
        w3 = await limiter.acquire("gst.gov.in")
        return w1, w2, w3

    w1, w2, w3 = asyncio.run(run())
    assert w1 == 0.0
    assert w2 == pytest.approx(3.5)
    assert w3 == 0.0
    assert sleeps == [pytest.approx(3.5)]


def test_source_registry_sync_and_domain_status(
    pg_session: Session, sources_cfg: SourcesConfig
) -> None:
    """sync_sources_to_db inserts and updates sources; check_domain_status classifies domains."""
    inserted = sync_sources_to_db(pg_session, sources_cfg)
    assert inserted == len(sources_cfg.allowed) + len(sources_cfg.blocked)
    updated = sync_sources_to_db(pg_session, sources_cfg)
    assert updated == inserted

    linkedin = pg_session.scalar(select(Source).where(Source.domain == "linkedin.com"))
    assert linkedin is not None
    assert linkedin.status == "blocked"
    assert check_domain_status("sub.mca.gov.in", sources_cfg) == "allowed"
    assert check_domain_status("instagram.com", sources_cfg) == "blocked"
    assert check_domain_status("random.org", sources_cfg) == "unlisted"


def test_suppression_stores_hash_not_raw_value(pg_session: Session) -> None:
    """Suppression stores SHA-256 hash only and matches case-insensitively."""
    raw_email = "Founder@Example.IN"
    entry = add_suppression(pg_session, raw_email, reason="opt_out")
    duplicate = add_suppression(pg_session, "founder@example.in", reason="opt_out")
    pg_session.commit()

    assert entry.id == duplicate.id
    assert entry.value_hash == hash_contact_value(raw_email)
    assert raw_email.lower() not in entry.value_hash
    assert is_suppressed(pg_session, "founder@example.in") is True
    assert is_suppressed(pg_session, "other@example.in") is False

    stored = pg_session.scalar(select(Suppression).where(Suppression.id == entry.id))
    assert stored is not None
    assert stored.value_hash == hash_contact_value("founder@example.in")


def test_basis_validation_and_outreach_eligibility() -> None:
    """Contacts with basis='none' or unconsented personal data are ineligible."""
    assert validate_basis("Public_Business_Listing") == "public_business_listing"
    with pytest.raises(ValueError):
        validate_basis("guessed")

    assert is_outreach_eligible(basis="public_business_listing", is_personal=False) is True
    assert is_outreach_eligible(basis="public_business_listing", is_personal=True) is False
    assert is_outreach_eligible(basis="consent_given", is_personal=True) is True
    assert is_outreach_eligible(basis="none", is_personal=False) is False
