# travel-planner-service/db/session.py
from __future__ import annotations

import os
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncEngine,
    async_sessionmaker,
    AsyncSession,
)

def _runtime_url() -> str:
    """
    Read SQLALCHEMY_DATABASE_URL from env and ensure we use the async driver.
    Migrations use psycopg2 (sync) via alembic.ini, but runtime uses asyncpg.
    """
    url = os.getenv("SQLALCHEMY_DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("SQLALCHEMY_DATABASE_URL is not set")

    # swap sync driver for async driver transparently
    return url.replace("postgresql+psycopg2", "postgresql+asyncpg")

DATABASE_URL = _runtime_url()

engine: AsyncEngine = create_async_engine(
    DATABASE_URL,
    future=True,
    pool_pre_ping=True,
)

SessionLocal = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
    class_=AsyncSession,
)

async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session
