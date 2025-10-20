from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

async def upsert_conversation(session: AsyncSession, conv_id: str, user_id: str):
    await session.execute(text("""
        INSERT INTO chat.conversations(id, user_id)
        VALUES (:id, :user)
        ON CONFLICT (id) DO UPDATE SET updated_at = now()
    """), {"id": conv_id, "user": user_id})

async def insert_message(session: AsyncSession, conv_id: str, role: str, content: str, meta: dict|None=None):
    await session.execute(text("""
        INSERT INTO chat.messages(id, conversation_id, role, content, meta)
        VALUES (gen_random_uuid(), :cid, :role, :content, :meta::jsonb)
    """), {"cid": conv_id, "role": role, "content": content, "meta": (meta or {})})
