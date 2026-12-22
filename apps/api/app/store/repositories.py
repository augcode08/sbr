"""Database repositories for Business and Source records.

Owns create and read operations for business and source tables only;
must not mutate business.unique_id or implement other domain workflows.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.store.ids import new_unique_id
from app.store.models import Business, Source


def create_business(
    session: Session,
    *,
    name: str,
    business_type: str,
    city: str,
    state: str,
    website: str | None = None,
    unique_id: str | None = None,
) -> Business:
    """Insert a new Business with an immutable unique_id."""
    business = Business(
        unique_id=unique_id or new_unique_id(),
        name=name,
        business_type=business_type,
        city=city,
        state=state,
        website=website,
    )
    session.add(business)
    session.flush()
    return business


def get_business_by_unique_id(session: Session, unique_id: str) -> Business | None:
    """Fetch a Business by its immutable unique_id."""
    stmt = select(Business).where(Business.unique_id == unique_id)
    return session.scalar(stmt)


def create_source(
    session: Session,
    *,
    domain: str,
    kind: str,
    status: str,
    rate_limit_seconds: int = 5,
    notes: str | None = None,
) -> Source:
    """Insert a new Source registry entry."""
    source = Source(
        domain=domain,
        kind=kind,
        status=status,
        rate_limit_seconds=rate_limit_seconds,
        notes=notes,
    )
    session.add(source)
    session.flush()
    return source


def get_source_by_domain(session: Session, domain: str) -> Source | None:
    """Fetch a Source entry by domain."""
    stmt = select(Source).where(Source.domain == domain)
    return session.scalar(stmt)
