# travel-planner-service/db/session.py
from __future__ import annotations

import os
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy import text

logger = logging.getLogger("travel-planner.db")

# Allow running without database by setting DATABASE_URL to empty string
ASYNC_URL = os.getenv("SQLALCHEMY_DATABASE_URL", "").strip()
if not ASYNC_URL:
    ASYNC_URL = os.getenv("DATABASE_URL", "").strip()

# Default to localhost PostgreSQL, but can be disabled
if not ASYNC_URL:
    ASYNC_URL = "postgresql+asyncpg://app:app@localhost:5432/travel"
    logger.warning("No DATABASE_URL set, using default: %s", ASYNC_URL)

# Flag to indicate if DB is available
DB_ENABLED = ASYNC_URL and ASYNC_URL != "disabled"

_engine: Optional[AsyncEngine] = None
SessionLocal: Optional[async_sessionmaker] = None

if DB_ENABLED:
    try:
        _engine = create_async_engine(
            ASYNC_URL,
            pool_pre_ping=True,
            pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
            max_overflow=int(os.getenv("DB_POOL_OVERFLOW", "5")),
            echo=False,
        )
        SessionLocal = async_sessionmaker(
            bind=_engine, class_=AsyncSession, expire_on_commit=False
        )
        logger.info("Database engine created: %s", ASYNC_URL.split("@")[-1] if "@" in ASYNC_URL else ASYNC_URL)
    except Exception as e:
        logger.warning("Failed to create database engine: %s. Running without persistence.", str(e))
        DB_ENABLED = False
        _engine = None
        SessionLocal = None
else:
    logger.warning("Database disabled. Service will run without persistence.")

@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    if not DB_ENABLED or not SessionLocal:
        raise RuntimeError("Database not available. Cannot create session.")
    async with SessionLocal() as session:
        yield session

async def ensure_schema() -> None:
    """
    Minimal schema bootstrap for planner.
    Returns silently if DB is disabled.
    """
    if not DB_ENABLED or not _engine:
        logger.info("Database disabled, skipping schema creation")
        return
    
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
    try:
        async with _engine.begin() as conn:
            await conn.execute(text(ddl_itins))
            await conn.execute(text(ddl_items))
        logger.info("Database schema ensured")
    except Exception as e:
        logger.error("Failed to ensure schema: %s", str(e))
        raise

async def ping_db() -> bool:
    """Check if database is available."""
    if not DB_ENABLED or not _engine:
        return False
    try:
        async with _engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False

engine = _engine
__all__ = ["engine", "SessionLocal", "get_session", "ensure_schema", "ping_db", "DB_ENABLED"]
