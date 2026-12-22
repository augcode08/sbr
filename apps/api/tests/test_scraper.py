"""Tests for P3 scraper pipeline, fetchers, extractors, worker, and retention.

Owns verification of all P3 acceptance criteria using recorded fixtures and mocked HTTP;
must never make live network calls.
"""

import io
import json
import os
import socket
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from app.compliance.rate_limit import DomainRateLimiter
from app.compliance.robots import RobotsCache
from app.compliance.source_registry import SourcesConfig, load_sources_config
from app.core.config import settings
from app.jobs.worker import claim_next_job, complete_job, enqueue_job, purge_expired_raw_captures
from app.scraper.fetchers.browser import fetch_with_browser, is_browser_enabled
from app.scraper.fetchers.http import HttpFetcher
from app.scraper.pipeline import run
from app.store.models import RawCapture, RequirementQuery
from PIL import Image
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _make_png(width: int, height: int, color: tuple[int, int, int]) -> bytes:
    """Create deterministic PNG bytes in memory for fixture responses."""
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class FakeClock:
    """Deterministic clock for rate limiter tests."""

    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture()
def pg_session() -> Generator[Session, None, None]:
    """Provide a PostgreSQL session and clean P3 tables before and after each test."""
    if os.environ.get("RUN_PG_TESTS") != "1":
        pytest.skip("Set RUN_PG_TESTS=1 with a running PostgreSQL 16 database")
    engine = create_engine(settings.database_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE raw_capture, business, requirement_query, source, job "
                "RESTART IDENTITY CASCADE"
            )
        )
    with Session(engine) as session:
        yield session
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE raw_capture, business, requirement_query, source, job "
                "RESTART IDENTITY CASCADE"
            )
        )
    engine.dispose()


def _build_fetcher(
    sources_cfg: SourcesConfig,
    fetched_urls: list[str],
    *,
    retry_once_503: bool = False,
) -> HttpFetcher:
    """Create an HttpFetcher backed by recorded fixtures and MockTransport."""
    html_bytes = (FIXTURES_DIR / "sample_business.html").read_bytes()
    office_png = _make_png(250, 250, (30, 80, 140))
    tiny_png = _make_png(50, 50, (200, 10, 10))
    attempts: dict[str, int] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        fetched_urls.append(url)
        attempts[url] = attempts.get(url, 0) + 1
        if retry_once_503 and url == "https://example.in/mehta" and attempts[url] == 1:
            return httpx.Response(503, content=b"busy")
        if url == "https://example.in/mehta":
            return httpx.Response(200, content=html_bytes)
        if url in {
            "https://example.in/images/office.png",
            "https://example.in/images/office_copy.png",
        }:
            return httpx.Response(200, content=office_png)
        if url == "https://example.in/images/tiny.png":
            return httpx.Response(200, content=tiny_png)
        return httpx.Response(404, content=b"not found")

    clock = FakeClock()

    async def fake_sleep(sec: float) -> None:
        clock.advance(sec)

    robots = RobotsCache(
        fetcher=lambda _u: "User-agent: *\nDisallow: /private\n",
        clock=clock,
    )
    limiter = DomainRateLimiter(min_interval_seconds=5.0, clock=clock, sleeper=fake_sleep)
    return HttpFetcher(
        sources=sources_cfg,
        robots=robots,
        rate_limiter=limiter,
        transport=httpx.MockTransport(handler),
        sleeper=fake_sleep,
        base_backoff_seconds=0.1,
    )


def test_sockets_are_blocked_in_tests() -> None:
    """conftest.py blocks live outbound socket connections."""
    with pytest.raises(RuntimeError, match="Live network calls are forbidden"):
        socket.create_connection(("example.com", 80), timeout=1)


def test_browser_fetcher_disabled_in_ci(monkeypatch: pytest.MonkeyPatch) -> None:
    """Browser fetcher refuses to run when CI=true."""
    monkeypatch.setenv("CI", "true")
    monkeypatch.setenv("PLAYWRIGHT_ENABLED", "1")
    assert is_browser_enabled() is False


def test_pipeline_captures_dedup_images_and_presence(
    pg_session: Session, tmp_path: Path
) -> None:
    """Pipeline creates provenance captures, skips denied/small/dup items, never fetches social."""
    query = RequirementQuery(geo="Pune, Maharashtra", business_type="ca_firm")
    pg_session.add(query)
    pg_session.commit()

    fetched_urls: list[str] = []
    fetcher = _build_fetcher(load_sources_config(), fetched_urls, retry_once_503=True)
    candidates = [
        "https://example.in/mehta",
        "https://example.in/private/secret",
        "https://www.linkedin.com/company/blocked",
    ]
    fixed_now = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)

    created = run(
        query.id,
        session=pg_session,
        fetcher=fetcher,
        candidate_urls=candidates,
        raw_store_path=tmp_path,
        now_fn=lambda: fixed_now,
    )

    # 1 text capture + 1 deduplicated >=200px image capture (tiny & duplicate skipped)
    assert len(created) == 2
    assert all(c.fetched_at == fixed_now for c in created)
    assert all(c.method == "http" for c in created)
    assert all(c.content_hash for c in created)
    assert all((tmp_path / c.content_ref).exists() for c in created)

    # Disallowed URLs & social presence links were never fetched
    assert "https://example.in/private/secret" not in fetched_urls
    assert "https://www.linkedin.com/company/blocked" not in fetched_urls
    assert not any("linkedin.com" in u or "instagram.com" in u for u in fetched_urls)

    text_cap = next(c for c in created if c.kind == "text")
    stored_json = json.loads((tmp_path / text_cap.content_ref).read_text(encoding="utf-8"))
    assert "https://www.linkedin.com/company/mehta-ca" in stored_json["presence_urls"]
    assert "https://instagram.com/mehtaca" in stored_json["presence_urls"]

    # Re-running on same fixtures produces 0 new captures
    rerun_created = run(
        query.id,
        session=pg_session,
        fetcher=fetcher,
        candidate_urls=candidates,
        raw_store_path=tmp_path,
        now_fn=lambda: fixed_now,
    )
    assert rerun_created == []


def test_retention_job_purges_expired_captures_and_files(
    pg_session: Session, tmp_path: Path
) -> None:
    """Retention job deletes raw_capture rows and files once retain_until passes."""
    query = RequirementQuery(geo="Pune, Maharashtra", business_type="ca_firm")
    pg_session.add(query)
    pg_session.commit()

    fetched_urls: list[str] = []
    fetcher = _build_fetcher(load_sources_config(), fetched_urls)
    t0 = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
    created = run(
        query.id,
        session=pg_session,
        fetcher=fetcher,
        candidate_urls=["https://example.in/mehta"],
        raw_store_path=tmp_path,
        now_fn=lambda: t0,
    )
    assert len(created) == 2

    # Before 90 days: nothing purged
    assert (
        purge_expired_raw_captures(
            pg_session, raw_store_path=tmp_path, now=t0 + timedelta(days=89)
        )
        == 0
    )
    # After 90 days: all expired rows and files deleted
    deleted = purge_expired_raw_captures(
        pg_session, raw_store_path=tmp_path, now=t0 + timedelta(days=91)
    )
    pg_session.commit()
    assert deleted == 2
    assert pg_session.scalars(select(RawCapture)).all() == []
    assert all(not (tmp_path / c.content_ref).exists() for c in created)


def test_db_worker_claims_and_completes_job(pg_session: Session) -> None:
    """DB-backed worker claims pending jobs with SKIP LOCKED and marks them completed."""
    job = enqueue_job(pg_session, "scrape", {"query_id": 1})
    pg_session.commit()

    claimed = claim_next_job(pg_session, job_type="scrape")
    assert claimed is not None
    assert claimed.id == job.id
    assert claimed.status == "running"
    assert claimed.attempts == 1

    complete_job(pg_session, claimed.id)
    pg_session.commit()
    pg_session.refresh(claimed)
    assert claimed.status == "completed"


def test_browser_fetcher_blocks_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """fetch_with_browser raises RuntimeError when CI=true."""
    import asyncio

    monkeypatch.setenv("CI", "true")
    robots = RobotsCache(fetcher=lambda _u: None)
    limiter = DomainRateLimiter()
    with pytest.raises(RuntimeError, match="disabled"):
        asyncio.run(
            fetch_with_browser(
                "https://example.in/mehta",
                sources=load_sources_config(),
                robots=robots,
                rate_limiter=limiter,
            )
        )
