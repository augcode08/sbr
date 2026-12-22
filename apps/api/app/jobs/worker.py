"""DB-backed job worker and raw capture retention purge job.

Owns claiming jobs with SELECT ... FOR UPDATE SKIP LOCKED and deleting expired raw captures;
must not run LLM analysis or outreach sending.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.store.models import Job, RawCapture


def enqueue_job(session: Session, job_type: str, payload: dict[str, Any]) -> Job:
    """Insert a pending job into the job table."""
    job = Job(type=job_type, payload=payload, status="pending", attempts=0)
    session.add(job)
    session.flush()
    return job


def claim_next_job(
    session: Session,
    *,
    job_type: str | None = None,
    now: datetime | None = None,
) -> Job | None:
    """Claim the next runnable job using SELECT ... FOR UPDATE SKIP LOCKED."""
    current = now or datetime.now(timezone.utc)
    stmt = (
        select(Job)
        .where(Job.status == "pending", Job.run_after <= current)
        .order_by(Job.id)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if job_type is not None:
        stmt = stmt.where(Job.type == job_type)
    job = session.scalar(stmt)
    if job is None:
        return None
    job.status = "running"
    job.attempts += 1
    job.locked_at = current
    session.flush()
    return job


def complete_job(session: Session, job_id: int) -> None:
    """Mark a claimed job as completed."""
    job = session.get(Job, job_id)
    if job is not None:
        job.status = "completed"
        session.flush()


def fail_job(session: Session, job_id: int, error: str) -> None:
    """Mark a claimed job as failed with an explicit error message."""
    job = session.get(Job, job_id)
    if job is not None:
        job.status = "failed"
        job.error = error
        session.flush()


def purge_expired_raw_captures(
    session: Session,
    *,
    raw_store_path: Path | None = None,
    now: datetime | None = None,
) -> int:
    """Delete raw_capture rows and their files past retain_until."""
    current = now or datetime.now(timezone.utc)
    store_dir = raw_store_path or Path(settings.raw_store_path)
    expired = list(
        session.scalars(select(RawCapture).where(RawCapture.retain_until <= current))
    )
    for cap in expired:
        file_path = store_dir / cap.content_ref
        if file_path.exists():
            file_path.unlink()
        session.delete(cap)
    session.flush()
    return len(expired)
