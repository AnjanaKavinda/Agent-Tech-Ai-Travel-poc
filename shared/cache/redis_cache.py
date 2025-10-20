from __future__ import annotations
import os, json, asyncio, time
from typing import Optional, Any, Callable
import aioredis

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
_redis: aioredis.Redis | None = None

async def get_client() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = await aioredis.from_url(REDIS_URL, decode_responses=True)
    return _redis

async def get_json(key: str) -> Optional[Any]:
    r = await get_client()
    val = await r.get(key)
    if val is None:
        return None
    try:
        return json.loads(val)
    except Exception:
        return None

async def set_json(key: str, value: Any, ttl_sec: int = 300):
    r = await get_client()
    await r.set(key, json.dumps(value), ex=ttl_sec)

# In-flight coalescing: only one worker does the work; others await the result
async def get_or_set_json(key: str, producer: Callable[[], Any], ttl_sec: int = 300, lock_ttl: int = 30) -> Any:
    r = await get_client()
    val = await r.get(key)
    if val is not None:
        return json.loads(val)

    lock_key = f"lock:{key}"
    got_lock = await r.set(lock_key, "1", nx=True, ex=lock_ttl)
    if not got_lock:
        # someone else is producing; wait & try again
        start = time.time()
        while time.time() - start < lock_ttl:
            await asyncio.sleep(0.2)
            val = await r.get(key)
            if val is not None:
                return json.loads(val)
        # if still nothing, fall through to produce anyway
    # we have the lock (or lock expired)
    try:
        data = await producer() if asyncio.iscoroutinefunction(producer) else producer()
        await r.set(key, json.dumps(data), ex=ttl_sec)
        return data
    finally:
        await r.delete(lock_key)
