from __future__ import annotations
from typing import Any, Dict
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

async def upsert_conversation(s: AsyncSession, thread_id: str, user_id: str) -> None:
    await s.execute(
        text("""
        INSERT INTO conversations (thread_id, user_id)
        VALUES (:thread_id, :user_id)
        ON CONFLICT (thread_id) DO NOTHING
        """),
        {"thread_id": thread_id, "user_id": user_id},
    )

async def insert_message(
    s: AsyncSession,
    thread_id: str,
    role: str,
    content: str,
    meta: Dict[str, Any],
) -> None:
    await s.execute(
        text("""
        INSERT INTO messages (thread_id, role, content, meta)
        VALUES (:thread_id, :role, :content, CAST(:meta AS JSONB))
        """),
        {"thread_id": thread_id, "role": role, "content": content, "meta": meta},
    )
