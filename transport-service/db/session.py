from __future__ import annotations
import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine, async_sessionmaker, AsyncSession

ASYNC_URL = os.getenv("SQLALCHEMY_DATABASE_URL")
_engine: AsyncEngine = create_async_engine(ASYNC_URL, pool_pre_ping=True)
SessionLocal = async_sessionmaker(bind=_engine, class_=AsyncSession, expire_on_commit=False)

@asynccontextmanager
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as s:
        yield s
