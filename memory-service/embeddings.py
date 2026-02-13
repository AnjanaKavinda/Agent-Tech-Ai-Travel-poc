from __future__ import annotations
import os
import hashlib
import asyncio
from functools import lru_cache
from typing import List
from concurrent.futures import ThreadPoolExecutor

# Default: local embeddings (good quality, no API needed)
_EMBED_MODEL_NAME = os.getenv("EMBED_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")

_model = None
_executor = ThreadPoolExecutor(max_workers=2)

# Simple in-memory cache for embeddings (LRU with 1000 items)
@lru_cache(maxsize=1000)
def _get_cached_embedding(text_hash: str, text: str) -> tuple:
    """Cache wrapper - hash is used as key, text is the actual value to embed"""
    _lazy_load()
    vec = _model.encode([text], normalize_embeddings=True)[0].tolist()
    return tuple(vec)  # Return tuple for hashability

def _lazy_load():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(_EMBED_MODEL_NAME)
        # Set to evaluation mode and move to CPU explicitly
        _model.eval()

def _embed_texts_sync(texts: List[str]) -> List[List[float]]:
    """Synchronous embedding with caching"""
    results = []
    for text in texts:
        # Create hash of text for cache key
        text_hash = hashlib.md5(text.encode('utf-8')).hexdigest()
        cached_vec = _get_cached_embedding(text_hash, text)
        results.append(list(cached_vec))
    return results

async def embed_texts(texts: List[str]) -> List[List[float]]:
    """Async wrapper around embedding function"""
    # Run in thread pool to avoid blocking event loop
    loop = asyncio.get_event_loop()
    vecs = await loop.run_in_executor(_executor, _embed_texts_sync, texts)
    return vecs
