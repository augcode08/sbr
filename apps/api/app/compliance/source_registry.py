"""Source registry loader and domain allow/block lookup.

Owns loading allowed and blocked domains from config/sources.yaml into the source table;
must not perform HTTP fetching or robots.txt parsing.
"""

from pathlib import Path
from typing import Any, Literal, cast

import yaml
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.store.models import Source

SOURCES_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "sources.yaml"


class SourceEntry(BaseModel):
    """Single source registry entry from YAML."""

    domain: str
    kind: str
    rate_limit_seconds: int = 5
    notes: str | None = None


class SourcesConfig(BaseModel):
    """Allowed and blocked domain lists."""

    allowed: list[SourceEntry]
    blocked: list[SourceEntry]


def load_sources_config(path: Path = SOURCES_CONFIG_PATH) -> SourcesConfig:
    """Load allowed and blocked sources from YAML."""
    raw = cast(dict[str, Any], yaml.safe_load(path.read_text(encoding="utf-8")))
    return SourcesConfig.model_validate(raw)


def sync_sources_to_db(session: Session, config: SourcesConfig | None = None) -> int:
    """Upsert configured allowed and blocked sources into the source table."""
    cfg = config or load_sources_config()
    count = 0
    for status_val, entries in (("allowed", cfg.allowed), ("blocked", cfg.blocked)):
        for entry in entries:
            domain = entry.domain.strip().lower()
            existing = session.scalar(select(Source).where(Source.domain == domain))
            if existing is None:
                session.add(
                    Source(
                        domain=domain,
                        kind=entry.kind,
                        status=status_val,
                        rate_limit_seconds=entry.rate_limit_seconds,
                        notes=entry.notes,
                    )
                )
            else:
                existing.kind = entry.kind
                existing.status = status_val
                existing.rate_limit_seconds = entry.rate_limit_seconds
                existing.notes = entry.notes
            count += 1
    session.flush()
    return count


def _matches_domain(host: str, registered: str) -> bool:
    """Return True if host equals registered domain or is a subdomain of it."""
    return host == registered or host.endswith(f".{registered}")


def check_domain_status(
    domain: str,
    config: SourcesConfig,
) -> Literal["allowed", "blocked", "unlisted"]:
    """Determine whether a domain is explicitly blocked, allowed, or unlisted."""
    host = domain.strip().lower()
    if any(_matches_domain(host, entry.domain.lower()) for entry in config.blocked):
        return "blocked"
    if any(_matches_domain(host, entry.domain.lower()) for entry in config.allowed):
        return "allowed"
    return "unlisted"
