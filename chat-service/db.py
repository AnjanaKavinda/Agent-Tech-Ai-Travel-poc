from __future__ import annotations
import os
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine, async_sessionmaker, AsyncSession

ASYNC_URL = os.getenv("SQLALCHEMY_DATABASE_URL", "postgresql+asyncpg://app:app@user-db:5432/travel")

_engine: AsyncEngine = create_async_engine(
    ASYNC_URL, pool_pre_ping=True, pool_size=int(os.getenv("DB_POOL_SIZE","5")), max_overflow=int(os.getenv("DB_POOL_OVERFLOW","5"))
)
SessionLocal = async_sessionmaker(bind=_engine, class_=AsyncSession, expire_on_commit=False)

async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as s:
        yield s
