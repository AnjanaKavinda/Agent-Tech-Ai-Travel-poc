# chat-service/models.py
from __future__ import annotations

from typing import List, Dict, Any

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import TIMESTAMP, text, Text, JSON
import uuid
from pydantic import BaseModel

SCHEMA = "chat"

class Base(DeclarativeBase):
    pass

def gen_uuid() -> str:
    return str(uuid.uuid4())

class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[str] = mapped_column(primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))
    updated_at: Mapped[str] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))

class Message(Base):
    __tablename__ = "messages"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[str] = mapped_column(primary_key=True, default=gen_uuid)
    conversation_id: Mapped[str] = mapped_column(Text, nullable=False)  # FK enforced by DDL
    role: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))

class ChatRequest(BaseModel):
    thread_id: str
    user_id: str
    message: str

class ChatResponse(BaseModel):
    # Canonical fields expected by API consumers
    response: str
    prompt_suggestion: str
    travel_data_objects: List[Dict[str, Any]]
    meta: Dict[str, Any] = {}

    # Back-compat (your earlier shape)
    user_id: str | None = None
    thread_id: str | None = None
    text: str | None = None
    plan: Dict[str, Any] | None = None
    suggestions: List[str] | None = None