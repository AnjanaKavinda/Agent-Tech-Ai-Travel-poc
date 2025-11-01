# chat-service/repo.py
from __future__ import annotations
import json
from typing import Optional, Sequence
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

async def upsert_conversation(s: AsyncSession, thread_id: str, user_id: str) -> None:
    sql = text("""
        INSERT INTO chat.conversations (thread_id, user_id)
        VALUES (:thread_id, :user_id)
        ON CONFLICT (thread_id)
        DO UPDATE SET user_id = EXCLUDED.user_id, updated_at = NOW()
    """)
    await s.execute(sql, {"thread_id": thread_id, "user_id": user_id})

async def insert_message(
    s: AsyncSession,
    thread_id: str,
    role: str,
    content: str,
    meta: dict,
) -> int:
    sql = text("""
        INSERT INTO chat.messages (thread_id, role, content, meta)
        VALUES (:thread_id, :role, :content, CAST(:meta AS JSONB))
        RETURNING id
    """)
    row = (await s.execute(sql, {
        "thread_id": thread_id,
        "role": role,
        "content": content,
        "meta": json.dumps(meta or {}),
    })).fetchone()
    return int(row[0]) if row and row[0] is not None else 0

async def get_thread_messages(
    s: AsyncSession, thread_id: str, limit: int = 200, before_id: Optional[int] = None
) -> Sequence[tuple]:
    sql = """
      SELECT id, role, content, meta, created_at
      FROM chat.messages
      WHERE thread_id = :thread_id
        {and_before}
      ORDER BY created_at ASC, id ASC
      LIMIT :limit
    """
    and_before = "AND id < :before_id" if before_id else ""
    sql = sql.format(and_before=and_before)
    params = {"thread_id": thread_id, "limit": limit, **({"before_id": before_id} if before_id else {})}
    res = await s.execute(text(sql), params)
    return res.fetchall()

async def list_user_threads(
    s: AsyncSession, user_id: str, limit: int = 50
) -> Sequence[tuple]:
    res = await s.execute(text("""
      SELECT thread_id, created_at, updated_at
      FROM chat.conversations
      WHERE user_id = :user_id
      ORDER BY updated_at DESC
      LIMIT :limit
    """), {"user_id": user_id, "limit": limit})
    return res.fetchall()
