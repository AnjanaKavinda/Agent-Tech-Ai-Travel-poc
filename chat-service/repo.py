# chat-service/repo.py
from __future__ import annotations
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

async def upsert_conversation(s: AsyncSession, thread_id: str, user_id: str) -> None:
    sql = text("""
        INSERT INTO conversations (thread_id, user_id)
        VALUES (:thread_id, :user_id)
        ON CONFLICT (thread_id) DO UPDATE SET user_id = EXCLUDED.user_id
    """)
    await s.execute(sql, {"thread_id": thread_id, "user_id": user_id})

async def insert_message(s: AsyncSession, thread_id: str, role: str, content: str, meta: dict) -> int:
    sql = text("""
        INSERT INTO messages (thread_id, role, content, meta)
        VALUES (:thread_id, :role, :content, CAST(:meta AS JSONB))
        RETURNING id
    """)
    # meta must be a JSON string to CAST; SQLAlchemy will JSON-dump dict automatically if needed,
    # but to be explicit we convert here:
    import json
    res = await s.execute(sql, {
        "thread_id": thread_id,
        "role": role,
        "content": content,
        "meta": json.dumps(meta or {}),
    })
    row = res.fetchone()
    return int(row[0]) if row else 0
