"""Database engine and FastAPI session dependency.

Owns SQLAlchemy engine creation and request-scoped Session yielding;
must not contain domain queries or business logic.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import settings

_engine: Engine | None = None


def get_engine() -> Engine:
    """Return a lazily initialized SQLAlchemy Engine."""
    global _engine
    if _engine is None:
        _engine = create_engine(settings.database_url, pool_pre_ping=True)
    return _engine


def get_db() -> Generator[Session, None, None]:
    """Yield a database session for FastAPI request handlers."""
    with Session(get_engine()) as session:
        yield session
