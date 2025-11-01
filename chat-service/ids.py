# chat-service/ids.py
import os, uuid
try:
    import ulid  # pip install ulid-py  (optional, sortable ids)
    def new_thread_id() -> str:
        return str(ulid.new())
except Exception:
    def new_thread_id() -> str:
        # fallback
        return str(uuid.uuid4())
