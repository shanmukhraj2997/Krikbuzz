"""Async SQLAlchemy engine and session management."""

from collections.abc import AsyncGenerator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings


def _build_engine():
    kwargs = {"echo": False, "future": True}
    if settings.is_postgres:
        kwargs.update(
            pool_size=20,
            max_overflow=30,
            pool_pre_ping=True,
        )
    else:
        kwargs.update(connect_args={"timeout": 30})
    eng = create_async_engine(settings.async_database_url, **kwargs)

    # Enable WAL and foreign keys on SQLite for reliable local/test concurrency
    if not settings.is_postgres:
        @event.listens_for(eng.sync_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return eng


engine = _build_engine()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency providing a scoped async DB session."""
    async with AsyncSessionLocal() as session:
        yield session
