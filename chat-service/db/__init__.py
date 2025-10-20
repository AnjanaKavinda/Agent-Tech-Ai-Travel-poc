# chat-service/db/__init__.py
from .base import Base            # declarative_base()
from .models import engine, SessionLocal, get_session  # async engine + session

__all__ = ["Base", "engine", "SessionLocal", "get_session"]
