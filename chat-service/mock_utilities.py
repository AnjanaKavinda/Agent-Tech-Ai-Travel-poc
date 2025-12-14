"""
Drop-in mock utilities to run chat-service with NO database.

How to use:
1) Put this file at project root (same level as main.py).
2) Set env SKIP_DB=1 when running the app, OR import these into utility_funcs.py while DB is unavailable.
3) main.py will work as-is; the imports below expose the same function names used by main.py.

Functions:
- connect_database_and_get_a_thread_id() -> str         # returns a unique thread id
- save_conversation_thread_to_db(user_id, thread_id, conversation_history, user_config)
- fetch_conversation_thread_from_db(user_id, thread_id) -> dict | None
- call_get_updated_state(user_id, user_config, ...) -> (updated_config, travel_data_objects)

State is kept purely in-memory.
"""
from __future__ import annotations
import os, uuid, time
from typing import Dict, Any, Optional, Tuple, List

# In-memory store (per process)
_MOCK_THREADS: Dict[str, Dict[str, Any]] = {}
# key: f"{user_id}:{thread_id}" -> {conversation_history: list, user_config: dict, updated_at: float}

SKIP_DB = os.getenv("SKIP_DB", "1").lower() in {"1", "true", "yes", "on"}


def _key(user_id: str, thread_id: str) -> str:
    return f"{user_id}:{thread_id}"


def connect_database_and_get_a_thread_id() -> str:
    """Return a globally unique thread id (UUID4). No DB involved."""
    return str(uuid.uuid4())


def save_conversation_thread_to_db(
    user_id: str,
    thread_id: str,
    conversation_history: List[Dict[str, Any]],
    user_config: Dict[str, Any],
) -> None:
    """Persist to in-memory store. Safe if SKIP_DB is true."""
    if not thread_id:
        return
    _MOCK_THREADS[_key(user_id, thread_id)] = {
        "conversation_history": conversation_history or [],
        "user_config": user_config or {},
        "updated_at": time.time(),
    }


def fetch_conversation_thread_from_db(user_id: str, thread_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve from in-memory store. Returns None if not found."""
    return _MOCK_THREADS.get(_key(user_id, thread_id))


# --- Simple state update stub used by main.py ---
# Supports both the old and new signatures in our unified main.

def call_get_updated_state(
    user_id: str,
    user_config: Dict[str, Any],
    *_,
    **__,
) -> Tuple[Dict[str, Any], list]:
    """Very lightweight state evolution + demo travel objects.

    - Echoes back the config, but ensures user_id/thread_id are present.
    - Emits a tiny demo `travel_data_objects` array to let the UI render something.
    """
    cfg = dict(user_config or {})
    cfg.setdefault("user_id", user_id)
    cfg.setdefault("thread_id", cfg.get("thread_id") or "")

    sample_objs = [
        {
            "type": "day",
            "day": 1,
            "title": "Sample Day Plan",
            "blocks": [
                {"when": "morning", "text": "City walk & coffee"},
                {"when": "afternoon", "text": "Museum visit"},
                {"when": "evening", "text": "Dinner by the river"},
            ],
        }
    ]

    return cfg, sample_objs
