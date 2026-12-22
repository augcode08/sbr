"""Scraper pipeline collecting raw text, image, and presence captures.

Owns Stage 2 raw capture persistence with provenance and 90-day retention;
must not run LLM analysis, classify personal contacts, or bypass compliance/gate.py.
"""

import asyncio
import hashlib
import json
import logging
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.compliance.source_registry import (
    check_domain_status,
    load_sources_config,
    sync_sources_to_db,
)
from app.core.config import settings
from app.scraper.extractors.images import ExtractedImage, extract_images
from app.scraper.extractors.presence import extract_presence_urls
from app.scraper.extractors.text import extract_text
from app.scraper.fetchers.http import FetchDeniedError, HttpFetcher
from app.store.models import Business, RawCapture, RequirementQuery, Source
from app.store.repositories import create_business, get_source_by_domain

logger = logging.getLogger(__name__)

RAW_RETENTION_DAYS = 90


def _split_geo(geo: str) -> tuple[str, str]:
    """Split normalized 'City, State' or 'State' into (city, state)."""
    parts = [p.strip() for p in geo.split(",") if p.strip()]
    if len(parts) >= 2:
        return parts[0], parts[1]
    return parts[0], parts[0]


def _resolve_source(session: Session, domain: str) -> Source:
    """Resolve matching Source row for a permitted domain or subdomain."""
    cfg = load_sources_config()
    if check_domain_status(domain, cfg) != "allowed":
        raise ValueError(f"Domain '{domain}' is not an allowed source")
    for entry in cfg.allowed:
        if domain == entry.domain or domain.endswith(f".{entry.domain}"):
            src = get_source_by_domain(session, entry.domain)
            if src is None:
                sync_sources_to_db(session, cfg)
                src = get_source_by_domain(session, entry.domain)
            if src is not None:
                return src
    raise ValueError(f"Source row not found for domain '{domain}'")


def _get_or_create_business(
    session: Session,
    *,
    name: str,
    query: RequirementQuery,
    website: str,
) -> Business:
    """Return existing Business by website or create a new one with immutable unique_id."""
    existing = session.scalar(select(Business).where(Business.website == website))
    if existing is not None:
        return existing
    city, state = _split_geo(query.geo)
    return create_business(
        session,
        name=name[:255],
        business_type=query.business_type,
        city=city,
        state=state,
        website=website,
    )


def _save_capture_if_new(
    session: Session,
    *,
    business_id: int,
    source_id: int,
    url: str,
    kind: str,
    content_hash: str,
    rel_path: str,
    raw_bytes: bytes,
    raw_store_path: Path,
    fetched_at: datetime,
    method: str,
) -> RawCapture | None:
    """Persist raw bytes to disk and insert RawCapture if content_hash is new."""
    existing = session.scalar(
        select(RawCapture).where(
            RawCapture.business_id == business_id,
            RawCapture.content_hash == content_hash,
        )
    )
    if existing is not None:
        return None

    target = raw_store_path / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw_bytes)

    capture = RawCapture(
        business_id=business_id,
        source_id=source_id,
        url=url,
        kind=kind,
        content_ref=rel_path,
        content_hash=content_hash,
        fetched_at=fetched_at,
        method=method,
        retain_until=fetched_at + timedelta(days=RAW_RETENTION_DAYS),
    )
    session.add(capture)
    session.flush()
    return capture


def _store_image_capture(
    session: Session,
    *,
    business: Business,
    source_id: int,
    img: ExtractedImage,
    raw_store_path: Path,
    fetched_at: datetime,
) -> RawCapture | None:
    """Store one deduplicated image capture under RAW_STORE_PATH."""
    rel_path = f"{business.unique_id}/images/{img.phash}.{img.ext}"
    return _save_capture_if_new(
        session,
        business_id=business.id,
        source_id=source_id,
        url=img.url,
        kind="image",
        content_hash=img.phash,
        rel_path=rel_path,
        raw_bytes=img.content,
        raw_store_path=raw_store_path,
        fetched_at=fetched_at,
        method="http",
    )


async def run_async(
    query_id: int,
    *,
    session: Session,
    fetcher: HttpFetcher,
    candidate_urls: list[str],
    raw_store_path: Path | None = None,
    now_fn: Callable[[], datetime] | None = None,
) -> list[RawCapture]:
    """Fetch candidate URLs through the compliance gate and store RawCapture records."""
    query = session.get(RequirementQuery, query_id)
    if query is None:
        raise ValueError(f"RequirementQuery {query_id} not found")

    store_dir = raw_store_path or Path(settings.raw_store_path)
    clock = now_fn or (lambda: datetime.now(timezone.utc))
    created: list[RawCapture] = []

    for url in candidate_urls:
        try:
            fetched = await fetcher.fetch(url)
        except FetchDeniedError:
            continue

        domain = urlparse(url).netloc.lower()
        source = _resolve_source(session, domain)
        extracted = extract_text(fetched.text)
        presence_urls = extract_presence_urls(fetched.text, url)
        business = _get_or_create_business(
            session,
            name=extracted.title or domain,
            query=query,
            website=url,
        )

        payload = {
            "title": extracted.title,
            "meta_description": extracted.meta_description,
            "visible_text": extracted.visible_text,
            "contact_blocks": extracted.contact_blocks,
            "presence_urls": presence_urls,
        }
        payload_bytes = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        text_hash = hashlib.sha256(payload_bytes).hexdigest()
        fetched_at = clock()

        text_cap = _save_capture_if_new(
            session,
            business_id=business.id,
            source_id=source.id,
            url=url,
            kind="text",
            content_hash=text_hash,
            rel_path=f"{business.unique_id}/text/{text_hash[:16]}.json",
            raw_bytes=payload_bytes,
            raw_store_path=store_dir,
            fetched_at=fetched_at,
            method=fetched.method,
        )
        if text_cap is not None:
            created.append(text_cap)

        for img in await extract_images(fetched.text, url, fetcher):
            img_cap = _store_image_capture(
                session,
                business=business,
                source_id=source.id,
                img=img,
                raw_store_path=store_dir,
                fetched_at=fetched_at,
            )
            if img_cap is not None:
                created.append(img_cap)

    session.commit()
    return created


def run(
    query_id: int,
    *,
    session: Session,
    fetcher: HttpFetcher,
    candidate_urls: list[str],
    raw_store_path: Path | None = None,
    now_fn: Callable[[], datetime] | None = None,
) -> list[RawCapture]:
    """Synchronous entrypoint matching Section 3.4 pipeline contract."""
    return asyncio.run(
        run_async(
            query_id,
            session=session,
            fetcher=fetcher,
            candidate_urls=candidate_urls,
            raw_store_path=raw_store_path,
            now_fn=now_fn,
        )
    )
