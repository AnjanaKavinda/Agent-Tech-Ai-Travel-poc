# transport-service/models.py
from __future__ import annotations
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import TIMESTAMP, text, Text, JSON, Integer
import uuid
SCHEMA = "transport"
class Base(DeclarativeBase): pass
def gen_uuid() -> str: return str(uuid.uuid4())

class DayRoute(Base):
    __tablename__ = "day_routes"
    __table_args__ = {"schema": SCHEMA}
    id: Mapped[str] = mapped_column(primary_key=True, default=gen_uuid)
    user_id: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(Text, nullable=True)
    day: Mapped[int] = mapped_column(Integer, nullable=False)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    totals: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))

class Leg(Base):
    __tablename__ = "legs"
    __table_args__ = {"schema": SCHEMA}
    id: Mapped[str] = mapped_column(primary_key=True, default=gen_uuid)
    route_id: Mapped[str] = mapped_column(Text, nullable=False)
    frm: Mapped[str] = mapped_column(Text, nullable=False)
    to: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    distance_m: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_sec: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[str] = mapped_column(TIMESTAMP(timezone=True), server_default=text("now()"))
