# travel-planner-service/db/session.py
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy import text

ASYNC_URL = os.getenv(
    "SQLALCHEMY_DATABASE_URL",
    "postgresql+asyncpg://app:app@user-db:5432/travel",
)

_engine: AsyncEngine = create_async_engine(
    ASYNC_URL,
    pool_pre_ping=True,
    pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
    max_overflow=int(os.getenv("DB_POOL_OVERFLOW", "5")),
    echo=False,
)

SessionLocal = async_sessionmaker(
    bind=_engine, class_=AsyncSession, expire_on_commit=False
)

@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session

async def ensure_schema() -> None:
    """
    Minimal schema bootstrap for planner.
    """
    ddl_itins = """
    CREATE TABLE IF NOT EXISTS itineraries (
        id BIGSERIAL PRIMARY KEY,
        user_id TEXT NOT NULL,
        city TEXT NOT NULL,
        request_payload JSONB NOT NULL,
        created_at TIMESTAMPTZ DEFAULT NOW()
    );
    """
    ddl_items = """
    CREATE TABLE IF NOT EXISTS itinerary_items (
        id BIGSERIAL PRIMARY KEY,
        itinerary_id BIGINT NOT NULL REFERENCES itineraries(id) ON DELETE CASCADE,
        day INT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        title TEXT NOT NULL,
        location TEXT NOT NULL,
        tags TEXT[] DEFAULT ARRAY[]::TEXT[],
        meta JSONB DEFAULT '{}'::jsonb
    );
    """
    async with _engine.begin() as conn:
        await conn.execute(text(ddl_itins))
        await conn.execute(text(ddl_items))

async def ping_db() -> bool:
    try:
        async with _engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False

engine = _engine
__all__ = ["engine", "SessionLocal", "get_session", "ensure_schema", "ping_db"]
