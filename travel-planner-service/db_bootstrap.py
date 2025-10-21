from __future__ import annotations
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

DDL_ITINERARIES = """
CREATE TABLE IF NOT EXISTS itineraries (
  id               BIGSERIAL PRIMARY KEY,
  user_id          TEXT NOT NULL,
  city             TEXT NOT NULL,
  request_payload  JSONB NOT NULL,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""
DDL_ITINERARY_ITEMS = """
CREATE TABLE IF NOT EXISTS itinerary_items (
  id             BIGSERIAL PRIMARY KEY,
  itinerary_id   BIGINT NOT NULL REFERENCES itineraries(id) ON DELETE CASCADE,
  day            INT NOT NULL,
  start_time     TEXT NOT NULL,
  end_time       TEXT NOT NULL,
  title          TEXT NOT NULL,
  location       TEXT NOT NULL,
  tags           JSONB NOT NULL DEFAULT '[]'::jsonb,
  meta           JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""

async def ensure_planner_tables(session: AsyncSession) -> None:
    await session.execute(text(DDL_ITINERARIES))
    await session.execute(text(DDL_ITINERARY_ITEMS))
