from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from typing import Any, Optional


def _json_dumps(v: Any) -> str:
    return json.dumps(v, sort_keys=True, ensure_ascii=False, default=str)


def make_cache_key(prefix: str, payload: Any) -> str:
    s = _json_dumps(payload)
    h = hashlib.sha256(s.encode("utf-8")).hexdigest()
    return f"{prefix}:{h}"


@dataclass
class CacheItem:
    value: Any
    expires_at: float


class InMemoryTTLCache:
    def __init__(self, max_items: int = 2048):
        self._max_items = max_items
        self._store: dict[str, CacheItem] = {}

    def get(self, key: str) -> Optional[Any]:
        it = self._store.get(key)
        if not it:
            return None
        if it.expires_at < time.time():
            self._store.pop(key, None)
            return None
        return it.value

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        if len(self._store) >= self._max_items:
            # simple eviction: drop one arbitrary key
            self._store.pop(next(iter(self._store)), None)
        self._store[key] = CacheItem(value=value, expires_at=time.time() + ttl_seconds)


# Optional Redis cache (best-effort)
try:
    import redis  # type: ignore
except Exception:  # pragma: no cover
    redis = None  # type: ignore


class Cache:
    """Cache facade.

    Env:
    - ENABLE_CACHE=true|false (default true)
    - CACHE_TTL_SECONDS=300
    - REDIS_URL=redis://localhost:6379/0 (optional)

    If REDIS_URL is set and redis is importable, Redis is used.
    Otherwise we fall back to an in-memory TTL cache.
    """

    def __init__(self):
        self.enabled = os.getenv("ENABLE_CACHE", "true").lower() == "true"
        self.ttl_seconds = int(os.getenv("CACHE_TTL_SECONDS", "300"))

        self._mem = InMemoryTTLCache()
        self._redis = None

        redis_url = os.getenv("REDIS_URL")
        if self.enabled and redis_url and redis is not None:
            try:
                self._redis = redis.Redis.from_url(redis_url, decode_responses=True)
                self._redis.ping()
            except Exception:
                self._redis = None

    def get_json(self, key: str) -> Optional[Any]:
        if not self.enabled:
            return None
        if self._redis is not None:
            try:
                raw = self._redis.get(key)
                return json.loads(raw) if raw else None
            except Exception:
                return None
        return self._mem.get(key)

    def set_json(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        if not self.enabled:
            return
        ttl = ttl_seconds if ttl_seconds is not None else self.ttl_seconds
        if self._redis is not None:
            try:
                self._redis.setex(key, ttl, _json_dumps(value))
                return
            except Exception:
                pass
        self._mem.set(key, value, ttl)
