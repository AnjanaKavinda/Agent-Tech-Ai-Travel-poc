# chat-service/db/session.py
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# Single DSN env. When running FastAPI on your Mac (host), point to 127.0.0.1.
# When running inside Docker Compose on the same network as the DB, point to the service name (e.g., user-db).
SQLALCHEMY_DATABASE_URL = os.getenv(
    "SQLALCHEMY_DATABASE_URL",
    # default assumes Docker Compose service-to-service networking
    "postgresql+asyncpg://app:app@user-db:5432/travel",
)

# One engine / one pool for the whole process
_engine: AsyncEngine = create_async_engine(
    SQLALCHEMY_DATABASE_URL,
    pool_pre_ping=True,
    pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
    max_overflow=int(os.getenv("DB_POOL_OVERFLOW", "5")),
    future=True,
)

SessionLocal = async_sessionmaker(
    bind=_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)

@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Usage:
        async with get_session() as s:
            await s.execute(...)
            await s.commit()
    """
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            # session is closed by context manager
            pass


# -------- Schema management (idempotent) --------

async def ensure_schema() -> None:
    """
    Idempotently ensure the `chat` schema and its tables exist.

    - chat.conversations(thread_id TEXT PK, user_id TEXT, created_at, updated_at)
    - chat.messages(id SERIAL PK, thread_id FK → chat.conversations(thread_id), role, content, meta JSONB, created_at)
    """
    ddl = """
    CREATE SCHEMA IF NOT EXISTS chat;

    CREATE TABLE IF NOT EXISTS chat.conversations (
        thread_id   TEXT PRIMARY KEY,
        user_id     TEXT NOT NULL,
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS chat.messages (
        id          SERIAL PRIMARY KEY,
        thread_id   TEXT NOT NULL,
        role        TEXT NOT NULL CHECK (role IN ('user','assistant')),
        content     TEXT NOT NULL,
        meta        JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT fk_conversations
            FOREIGN KEY (thread_id) REFERENCES chat.conversations(thread_id)
            ON DELETE CASCADE
    );

    -- Helpful indexes
    CREATE INDEX IF NOT EXISTS idx_messages_thread_created
        ON chat.messages (thread_id, created_at DESC);
    CREATE INDEX IF NOT EXISTS idx_conversations_user_created
        ON chat.conversations (user_id, created_at DESC);
    """
    async with _engine.begin() as conn:
        await conn.execute(text(ddl))


async def ping_db() -> None:
    """Lightweight connectivity check."""
    async with _engine.begin() as conn:
        await conn.execute(text("SELECT 1"))
