"""Async database engine, session factory, and declarative base."""

import logging
from collections.abc import AsyncGenerator
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def _normalize_database_url(raw_url: str) -> tuple[str, dict]:
    """Normalize Neon/Supabase Postgres URLs for asyncpg compatibility."""
    url = raw_url.strip()
    connect_args: dict = {}

    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    if url.startswith("postgresql+asyncpg://"):
        parts = urlsplit(url)
        query_items = dict(parse_qsl(parts.query, keep_blank_values=True))
        sslmode = query_items.pop("sslmode", None)
        query_items.pop("channel_binding", None)
        if sslmode and sslmode.lower() != "disable":
            connect_args["ssl"] = True
        url = urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(query_items), parts.fragment)
        )

    return url, connect_args


def get_engine() -> AsyncEngine:
    """Create or return the singleton async SQLAlchemy engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        db_url, connect_args = _normalize_database_url(settings.database_url)
        engine_kwargs: dict = {
            "echo": settings.debug,
            "future": True,
        }
        if db_url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
            engine_kwargs["connect_args"] = connect_args
        else:
            if connect_args:
                engine_kwargs["connect_args"] = connect_args
            engine_kwargs["pool_pre_ping"] = True
            engine_kwargs["pool_size"] = 5
            engine_kwargs["max_overflow"] = 10

        _engine = create_async_engine(db_url, **engine_kwargs)
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Create or return the singleton async session factory."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency providing a transactional async database session."""
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """Ensure tables exist on startup (safe complement to Alembic migrations)."""
    # Import models so metadata is fully populated
    from app.models import conversation, memory, message  # noqa: F401

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schema verified.")


async def close_db() -> None:
    """Dispose the database engine cleanly on shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
        logger.info("Database engine closed.")
