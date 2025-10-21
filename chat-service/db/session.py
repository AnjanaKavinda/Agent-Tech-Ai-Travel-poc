# chat-service/db/session.py
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import text

import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@user-db:5432/postgres")

engine: AsyncEngine = create_async_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False, autoflush=False, autocommit=False
)

@asynccontextmanager
async def get_session() -> AsyncIterator[AsyncSession]:
    s = SessionLocal()
    try:
        yield s
    finally:
        await s.close()

async def ensure_schema() -> None:
    """
    Create minimal tables if they don't exist. (Idempotent)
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
        await conn.execute(text(create_sql))

async def ping_db() -> None:
    async with engine.begin() as conn:
        await conn.execute(text("SELECT 1"))
