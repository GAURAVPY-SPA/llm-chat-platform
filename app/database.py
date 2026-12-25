"""Database connection (SQLAlchemy 2.0 + MySQL via PyMySQL)."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    """Parent class of all ORM models (see models.py)."""


def make_engine(url: str):
    kwargs = {"pool_pre_ping": True}  # drop dead connections (e.g. after a DB restart)
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}  # only used by tests
    elif url.startswith("mysql"):
        # utf8mb4 stores every character (emoji too). TRADITIONAL is a strict mode: MySQL
        # reports an error for text that is too long instead of silently cutting it.
        kwargs["connect_args"] = {"charset": "utf8mb4", "sql_mode": "TRADITIONAL"}
    return create_engine(url, **kwargs)


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one database session per request, always closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables that don't exist yet (called on startup)."""
    from . import models  # noqa: F401  (registers the models on Base)

    Base.metadata.create_all(bind=engine)
