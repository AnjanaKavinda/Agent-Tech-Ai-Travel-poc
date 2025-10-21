# chat-service/repo.py
from __future__ import annotations
from typing import Any, Dict
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

async def upsert_conversation(s: AsyncSession, thread_id: str, user_id: str) -> None:
    sql = text("""
        INSERT INTO conversations (thread_id, user_id)
        VALUES (:thread_id, :user_id)
        ON CONFLICT (thread_id) DO UPDATE
          SET user_id = EXCLUDED.user_id
    """)
    await s.execute(sql, {"thread_id": thread_id, "user_id": user_id})

async def insert_message(
    s: AsyncSession, thread_id: str, role: str, text_value: str, meta: Dict[str, Any]
) -> None:
    sql = text("""
        INSERT INTO messages (thread_id, role, text, meta)
        VALUES (:thread_id, :role, :text_value, CAST(:meta AS JSONB))
    """)
    await s.execute(sql, {
        "thread_id": thread_id,
        "role": role,
        "text_value": text_value,
        "meta": meta,
    })
