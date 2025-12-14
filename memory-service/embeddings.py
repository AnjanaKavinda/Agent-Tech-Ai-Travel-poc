from __future__ import annotations
import os
from typing import List

# Default: local embeddings (good quality, no API needed)
_EMBED_MODEL_NAME = os.getenv("EMBED_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")

_model = None

def _lazy_load():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(_EMBED_MODEL_NAME)

def embed_texts(texts: List[str]) -> List[List[float]]:
    _lazy_load()
    # normalize_embeddings=True makes cosine similarity nicer
    vecs = _model.encode(texts, normalize_embeddings=True).tolist()
    return vecs
