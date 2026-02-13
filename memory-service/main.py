from __future__ import annotations

import os
import asyncio
import json
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel

from db import get_session, ensure_schema, to_pgvector
from embeddings import embed_texts
from sqlalchemy import text

SERVICE_TOKEN = os.getenv("SERVICE_TOKEN", "internal")
VECTOR_DIM = int(os.getenv("VECTOR_DIM", "384"))

class AddMemoryRequest(BaseModel):
    user_id: str
    thread_id: str
    user_response: str
    model_response: str
    meta: Dict[str, Any] = {}

class SearchMemoryRequest(BaseModel):
    user_id: str
    thread_id: Optional[str] = None
    query: List[str]
    top_k: int = 8

app = FastAPI(title="memory-service", version="1.0.0")

@app.on_event("startup")
async def _startup():
    await ensure_schema()

@app.get("/healthz")
async def healthz():
    return {"status": "ok"}

def _auth(x_service_auth: Optional[str]):
    if (x_service_auth or "") != SERVICE_TOKEN:
        raise HTTPException(status_code=401, detail="unauthorized")

@app.post("/add_to_memory")
async def add_to_memory(req: AddMemoryRequest, x_service_auth: Optional[str] = Header(default=None, alias="X-Service-Auth")):
    _auth(x_service_auth)

    # store both user + assistant turns as separate memory rows (better retrieval)
    texts = [req.user_response, req.model_response]
    vecs = await embed_texts(texts)  # Now async!

    rows = [
        ("user", req.user_response, vecs[0]),
        ("assistant", req.model_response, vecs[1]),
    ]

    async with get_session() as s:
        for role, content, emb in rows:
            await s.execute(
                text(f"""
                    INSERT INTO memory.memories (user_id, thread_id, role, content, embedding, meta)
                    VALUES (:user_id, :thread_id, :role, :content, CAST(:emb AS vector({VECTOR_DIM})), CAST(:meta AS jsonb))
                """),
                {
                    "user_id": req.user_id,
                    "thread_id": req.thread_id,
                    "role": role,
                    "content": content,
                    "emb": to_pgvector(emb),
                    "meta": json.dumps(req.meta),  # Convert dict to JSON string
                },
            )
        await s.commit()

    return {"status": "stored"}

@app.post("/search_memory")
async def search_memory(req: SearchMemoryRequest, x_service_auth: Optional[str] = Header(default=None, alias="X-Service-Auth")):
    _auth(x_service_auth)

    if not req.query:
        return {"results": []}

    # embed the queries and search with best one (or you can merge later)
    qvec = (await embed_texts([" ".join(req.query)]))[0]  # Now async!
    qvec_str = to_pgvector(qvec)

    thread_filter = ""
    params: Dict[str, Any] = {"user_id": req.user_id, "qvec": qvec_str, "k": req.top_k}

    if req.thread_id:
        thread_filter = "AND thread_id = :thread_id"
        params["thread_id"] = req.thread_id

    sql = f"""
      SELECT id, role, content, meta,
             (1 - (embedding <=> CAST(:qvec AS vector({VECTOR_DIM})))) AS score,
             created_at
      FROM memory.memories
      WHERE user_id = :user_id
        {thread_filter}
      ORDER BY embedding <=> CAST(:qvec AS vector({VECTOR_DIM})) ASC
      LIMIT :k
    """

    async with get_session() as s:
        rows = (await s.execute(text(sql), params)).fetchall()

    results = []
    for r in rows:
        results.append({
            "id": int(r[0]),
            "role": r[1],
            "text": r[2],
            "meta": r[3] or {},
            "score": float(r[4]) if r[4] is not None else 0.0,
            "created_at": str(r[5]),
        })

    return {"results": results}
