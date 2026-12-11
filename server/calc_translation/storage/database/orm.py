from pathlib import Path
from typing import AsyncGenerator

from calc_translation.config import settings
from calc_translation.data_paths import database_path
from sqlalchemy import event, text
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def _to_sqlalchemy_database_url(database_url: str | None) -> str:
    if database_url is None:
        return f"sqlite+aiosqlite:///{database_path()}"
    if database_url.startswith("sqlite:"):
        return database_url.replace("sqlite:", "sqlite+aiosqlite:", 1)
    if database_url.startswith("postgresql+asyncpg://"):
        return database_url
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if database_url.startswith("postgres://"):
        return database_url.replace("postgres://", "postgresql+asyncpg://", 1)
    return database_url


SQLALCHEMY_DATABASE_URL = _to_sqlalchemy_database_url(settings.DATABASE_URL)


def create_database_engine(database_url: str) -> AsyncEngine:
    db_engine = create_async_engine(database_url, pool_pre_ping=True)
    if db_engine.dialect.name == "sqlite":

        @event.listens_for(db_engine.sync_engine, "connect")
        def configure_sqlite(connection, _record):
            cursor = connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA busy_timeout=5000")
            finally:
                cursor.close()

    return db_engine


engine = create_database_engine(SQLALCHEMY_DATABASE_URL)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


def upsert(table):
    """Return the configured dialect's INSERT with ON CONFLICT support."""
    if using_sqlite():
        return sqlite_insert(table)
    return postgres_insert(table)


def using_sqlite() -> bool:
    return engine.dialect.name == "sqlite"


async def init_orm() -> None:
    from . import models

    sqlite = using_sqlite()
    if sqlite and engine.url.database not in {None, "", ":memory:"}:
        Path(engine.url.database).parent.mkdir(parents=True, exist_ok=True)
        async with engine.connect() as conn:
            await conn.execute(text("PRAGMA journal_mode=WAL"))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if not sqlite:
            for statement in models.POST_CREATE_STATEMENTS:
                await conn.execute(text(statement))


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
