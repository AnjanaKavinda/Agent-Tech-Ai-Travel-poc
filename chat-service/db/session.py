# chat-service/db/session.py
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    create_async_engine,
    async_sessionmaker,
)
from sqlalchemy import text

# -------------------------------------------------------------------
# DATABASE_URL
# -------------------------------------------------------------------
# Default to localhost for local (PyCharm) runs. Override via env when in Docker:
#   DATABASE_URL=postgresql+asyncpg://postgres:postgres@user-db:5432/postgres
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/postgres",
)

# -------------------------------------------------------------------
# Engine & Session
# -------------------------------------------------------------------
engine: AsyncEngine = create_async_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)

@asynccontextmanager
async def get_session() -> AsyncIterator[AsyncSession]:
    """
    Async session context manager. Rolls back on error and always closes.
    """
    session = SessionLocal()
    try:
        yield session
        # Commit is controlled by caller (so they can batch). Example:
        # async with get_session() as s:
        #     ... await s.commit()
    except Exception:
        # Let caller decide to handle, but ensure the transaction is clean.
        try:
            await session.rollback()
        except Exception:
            pass
        raise
    finally:
        await session.close()

# -------------------------------------------------------------------
# Schema management
# -------------------------------------------------------------------
async def ensure_schema() -> None:
    """
    Create minimal tables if they don't exist. Idempotent.
    Uses exec_driver_sql to allow multiple statements.
    """
    create_sql = """
    CREATE TABLE IF NOT EXISTS conversations (
        thread_id TEXT PRIMARY KEY,
        user_id   TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS messages (
        id SERIAL PRIMARY KEY,
        thread_id TEXT NOT NULL,
        role TEXT NOT NULL CHECK (role IN ('user','assistant')),
        content TEXT NOT NULL,
        meta JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        FOREIGN KEY (thread_id) REFERENCES conversations(thread_id) ON DELETE CASCADE
    );
    """
    async with engine.begin() as conn:
        # exec_driver_sql supports multi-statement strings in async mode
        await conn.exec_driver_sql(create_sql)

# -------------------------------------------------------------------
# Health check
# -------------------------------------------------------------------
async def ping_db() -> bool:
    """
    Return True if DB is reachable, False otherwise.
    """
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
