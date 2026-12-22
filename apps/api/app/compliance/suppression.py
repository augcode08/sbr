"""Suppression list operations using SHA-256 hashes.

Owns adding and checking suppressed contact values without storing raw PII;
must not log or persist raw contact values in the suppression table.
"""

import hashlib
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.store.models import Suppression

logger = logging.getLogger(__name__)


def hash_contact_value(value: str) -> str:
    """Return lowercase-normalized SHA-256 hex digest for a contact value."""
    normalized = value.strip().lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def add_suppression(session: Session, value: str, reason: str) -> Suppression:
    """Add a hashed contact value to suppression if not already present."""
    value_hash = hash_contact_value(value)
    existing = session.scalar(select(Suppression).where(Suppression.value_hash == value_hash))
    if existing is not None:
        return existing
    entry = Suppression(value_hash=value_hash, reason=reason)
    session.add(entry)
    session.flush()
    logger.info("suppression_added", extra={"value_hash": value_hash[:12], "reason": reason})
    return entry


def is_suppressed(session: Session, value: str) -> bool:
    """Return True if the hashed contact value exists in suppression."""
    value_hash = hash_contact_value(value)
    found = session.scalar(select(Suppression.id).where(Suppression.value_hash == value_hash))
    return found is not None
