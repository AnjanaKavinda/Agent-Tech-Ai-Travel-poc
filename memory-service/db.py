from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator, List
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

SQLALCHEMY_DATABASE_URL = os.getenv(
    "SQLALCHEMY_DATABASE_URL",
    "postgresql+asyncpg://app:app@user-db:5432/travel",
)

VECTOR_DIM = int(os.getenv("VECTOR_DIM", "384"))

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
    async with SessionLocal() as session:
        yield session

async def ensure_schema() -> None:
    """Create schema and tables separately to avoid prepared statement issues"""
    async with _engine.begin() as conn:
        # Step 1: Create extension
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        
        # Step 2: Create schema
        await conn.execute(text("CREATE SCHEMA IF NOT EXISTS memory"))
        
        # Step 3: Create table
        await conn.execute(text(f"""
            CREATE TABLE IF NOT EXISTS memory.memories (
                id          BIGSERIAL PRIMARY KEY,
                user_id     TEXT NOT NULL,
                thread_id   TEXT NOT NULL,
                role        TEXT NOT NULL,
                content     TEXT NOT NULL,
                embedding   vector({VECTOR_DIM}) NOT NULL,
                meta        JSONB NOT NULL DEFAULT '{{}}'::jsonb,
                created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """))
        
        # Step 4: Create time index
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_memory_user_thread_time
                ON memory.memories (user_id, thread_id, created_at DESC)
        """))
        
        # Step 5: Create vector index
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_memory_embedding_ivfflat
                ON memory.memories USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = 100)
        """))

def to_pgvector(vec: List[float]) -> str:
    # pgvector string format: [0.1,0.2,...]
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
