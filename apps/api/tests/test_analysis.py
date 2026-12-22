"""Tests for P4 analysis module (schema, redaction, retry, versioning, LLM gate).

Owns verification of all P4 acceptance criteria using FakeLLMClient only;
must never call live Gemini or external networks.
"""

import json
import logging
import os
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from app.analysis.llm_client import FakeLLMClient, GeminiLLMClient
from app.analysis.profile_builder import ProfileBuildError, build
from app.analysis.schemas import BusinessProfile
from app.core.config import settings
from app.store.models import BusinessProfile as BusinessProfileRow
from app.store.models import RawCapture, Source
from app.store.repositories import create_business
from pydantic import ValidationError
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session


@pytest.fixture()
def pg_session() -> Generator[Session, None, None]:
    """Provide a PostgreSQL session and clean P4 tables before and after each test."""
    if os.environ.get("RUN_PG_TESTS") != "1":
        pytest.skip("Set RUN_PG_TESTS=1 with a running PostgreSQL 16 database")
    engine = create_engine(settings.database_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE business_profile, raw_capture, source, business "
                "RESTART IDENTITY CASCADE"
            )
        )
    with Session(engine) as session:
        yield session
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE business_profile, raw_capture, source, business "
                "RESTART IDENTITY CASCADE"
            )
        )
    engine.dispose()


def _seed_business_with_capture(
    session: Session,
    tmp_path: Path,
    *,
    raw_text: str = (
        "Mehta & Co Chartered Accountants in Pune. "
        "Services: GST filing, Audit. Email: info@mehtaca.in"
    ),
) -> tuple[int, int]:
    """Seed one Business, Source, and text RawCapture on disk."""
    biz = create_business(
        session,
        name="Mehta & Co",
        business_type="ca_firm",
        city="Pune",
        state="Maharashtra",
        website="https://example.in/mehta",
    )
    src = Source(domain="example.in", kind="website", status="allowed", rate_limit_seconds=5)
    session.add(src)
    session.flush()

    rel_ref = f"{biz.unique_id}/text/sample.json"
    target = tmp_path / rel_ref
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"visible_text": raw_text}), encoding="utf-8")

    now = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
    cap = RawCapture(
        business_id=biz.id,
        source_id=src.id,
        url="https://example.in/mehta",
        kind="text",
        content_ref=rel_ref,
        content_hash="abc123",
        fetched_at=now,
        method="http",
        retain_until=now + timedelta(days=90),
    )
    session.add(cap)
    session.commit()
    return biz.id, cap.id


def _valid_profile_json(capture_id: int, description: str = "CA firm in Pune.") -> str:
    """Return a valid BusinessProfile JSON string backed by capture_id."""
    return json.dumps(
        {
            "name": "Mehta & Co",
            "business_type": "ca_firm",
            "description": description,
            "services": ["GST filing", "Audit"],
            "location": {"city": "Pune", "state": "Maharashtra", "address": None},
            "public_contact": {
                "email": "info@mehtaca.in",
                "phone": None,
                "website": "https://example.in/mehta",
            },
            "online_presence": None,
            "languages": ["English"],
            "evidence": {
                "name": [capture_id],
                "business_type": [capture_id],
                "description": [capture_id],
                "services": [capture_id],
                "location": [capture_id],
                "public_contact": [capture_id],
                "languages": [capture_id],
            },
            "confidence": {"services": 0.9, "location": 0.95},
        }
    )


def test_build_returns_valid_profile_with_evidence(pg_session: Session, tmp_path: Path) -> None:
    """Given fixture captures, build() returns a valid BusinessProfile with evidence IDs."""
    biz_id, cap_id = _seed_business_with_capture(pg_session, tmp_path)
    fake = FakeLLMClient([_valid_profile_json(cap_id)])

    profile = build(biz_id, session=pg_session, llm_client=fake, raw_store_path=tmp_path)
    assert profile.name == "Mehta & Co"
    assert profile.evidence["services"] == [cap_id]
    assert profile.online_presence is None


def test_profile_without_evidence_rejected() -> None:
    """A non-null field lacking evidence capture IDs is rejected by the validator."""
    with pytest.raises(ValidationError, match="no evidence capture IDs"):
        BusinessProfile(
            name="Mehta & Co",
            business_type="ca_firm",
            description="Invented description",
            evidence={"name": [1], "business_type": [1]},
        )


def test_personal_data_redacted_from_prompt(pg_session: Session, tmp_path: Path) -> None:
    """Personal emails and phone numbers are removed from the prompt sent to LLMClient."""
    biz_id, cap_id = _seed_business_with_capture(
        pg_session,
        tmp_path,
        raw_text=(
            "Founder email: founder.mehta@gmail.com, mobile +91 9876543210. "
            "Office email: info@mehtaca.in"
        ),
    )
    fake = FakeLLMClient([_valid_profile_json(cap_id)])
    build(biz_id, session=pg_session, llm_client=fake, raw_store_path=tmp_path)

    sent_prompt = fake.prompts_received[0]
    assert "founder.mehta@gmail.com" not in sent_prompt
    assert "9876543210" not in sent_prompt
    assert "[REDACTED_PERSONAL_EMAIL]" in sent_prompt
    assert "[REDACTED_PHONE]" in sent_prompt
    assert "info@mehtaca.in" in sent_prompt


def test_malformed_response_retried_and_fails_cleanly(
    pg_session: Session,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Malformed JSON is retried once; two failures log error and save nothing."""
    biz_id, cap_id = _seed_business_with_capture(pg_session, tmp_path)

    # 1st malformed -> 2nd valid succeeds
    retry_ok = FakeLLMClient(["{not valid json", _valid_profile_json(cap_id)])
    profile = build(biz_id, session=pg_session, llm_client=retry_ok, raw_store_path=tmp_path)
    assert profile.name == "Mehta & Co"
    assert len(retry_ok.prompts_received) == 2

    # 2 malformed -> fails cleanly with logged error and no new row saved
    retry_fail = FakeLLMClient(["{bad1", "{bad2"])
    with caplog.at_level(logging.WARNING), pytest.raises(ProfileBuildError):
        build(biz_id, session=pg_session, llm_client=retry_fail, raw_store_path=tmp_path)

    assert "profile_validation_failed" in caplog.text
    rows = pg_session.scalars(
        select(BusinessProfileRow).where(BusinessProfileRow.business_id == biz_id)
    ).all()
    assert len(rows) == 1


def test_profile_versioning_creates_n_plus_1(pg_session: Session, tmp_path: Path) -> None:
    """Profile versions are immutable; re-running build() creates version N+1."""
    biz_id, cap_id = _seed_business_with_capture(pg_session, tmp_path)
    fake = FakeLLMClient(
        [
            _valid_profile_json(cap_id, description="Version 1"),
            _valid_profile_json(cap_id, description="Version 2"),
        ]
    )

    build(biz_id, session=pg_session, llm_client=fake, raw_store_path=tmp_path)
    build(biz_id, session=pg_session, llm_client=fake, raw_store_path=tmp_path)

    rows = list(
        pg_session.scalars(
            select(BusinessProfileRow)
            .where(BusinessProfileRow.business_id == biz_id)
            .order_by(BusinessProfileRow.version)
        )
    )
    assert [r.version for r in rows] == [1, 2]
    assert rows[0].data["description"] == "Version 1"
    assert rows[1].data["description"] == "Version 2"


def test_gemini_client_blocked_without_llm_live(monkeypatch: pytest.MonkeyPatch) -> None:
    """GeminiLLMClient refuses live calls unless LLM_LIVE=1 is set."""
    monkeypatch.delenv("LLM_LIVE", raising=False)
    client = GeminiLLMClient(api_key="dummy-key")
    with pytest.raises(RuntimeError, match="LLM_LIVE=1"):
        client.generate_json("hello", BusinessProfile)
