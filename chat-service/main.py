from __future__ import annotations

import os
import uuid
import asyncio
from typing import Any, Dict, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

# ── Patch zone (1): neutralize stray sync google.genai.Client finalizer ───────
try:
    import google.genai.client as _ggc  # type: ignore
    def _safe_client_del(self):  # type: ignore
        try:
            close = getattr(self, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    pass
        except Exception:
            pass
    if hasattr(_ggc, "Client") and hasattr(_ggc.Client, "__del__"):
        _ggc.Client.__del__ = _safe_client_del  # type: ignore
except Exception:
    pass

# ── Patch zone (2): guard BaseApiClient.aclose against missing httpx client ──
try:
    from google.genai._api_client import BaseApiClient  # type: ignore
    async def _safe_aclose(self):  # type: ignore
        cli = getattr(self, "_async_httpx_client", None)
        if cli is not None:
            try:
                await cli.aclose()
            except Exception:
                pass
    if hasattr(BaseApiClient, "aclose"):
        BaseApiClient.aclose = _safe_aclose  # type: ignore
except Exception:
    pass

# ── Google GenAI (Async) — optional ------------------------------------------
try:
    from google.genai import AsyncClient as GenAIAsyncClient  # type: ignore
except Exception:
    GenAIAsyncClient = None  # type: ignore
GENAI_API_KEY = os.getenv("GOOGLE_GENAI_API_KEY", "")

# ── Schemas (fallbacks) -------------------------------------------------------
try:
    from agent_prompts_schemas import ChatInput, ChatResponse
except Exception:
    class ChatInput(BaseModel):
        message: str
        thread_id: Optional[str] = None
    class ChatResponse(BaseModel):
        user_id: str
        thread_id: str
        text: str
        plan: Optional[Dict[str, Any]] = None
        suggestions: list[str] = []
        meta: Dict[str, Any] = {}

# ── Orchestrator (fallback) ---------------------------------------------------
try:
    from multi_agents import invoke_agent
except Exception:
    async def invoke_agent(user_id: str, message: str, state: Dict[str, Any], planner_call):
        plan = await planner_call({"user_id": user_id, "destination": state.get("last_city") or "Destination"})
        return {"text": "Okay.", "plan": plan}

# ── Utility funcs (fallbacks) -------------------------------------------------
try:
    from utility_funcs import (
        call_get_updated_state,
        connect_database,
        save_conversation_thread_to_db,
        fetch_conversation_thread_from_db,
    )
except Exception:
    def call_get_updated_state(**kw): return kw
    def connect_database(): pass
    def save_conversation_thread_to_db(**kw): pass
    def fetch_conversation_thread_from_db(user_id, thread_id): return None

# ── Shared robust ServiceClient ----------------------------------------------
import httpx
class ServiceClient:
    def __init__(self, base_url: str, default_headers: Optional[Dict[str, str]] = None):
        self.base_url = base_url.rstrip("/")
        self.default_headers = default_headers or {}
    async def post_json(
        self,
        path: str,
        json: Dict[str, Any],
        extra_headers: Optional[Dict[str, str]] = None,
        timeout: Optional[httpx.Timeout] = None,
        retries: int = 2,
        backoff: float = 0.4,
    ) -> Any:
        url = f"{self.base_url}{path}"
        headers = {**self.default_headers, **(extra_headers or {})}
        timeout = timeout or httpx.Timeout(8.0, connect=2.0)
        last_err = None
        async with httpx.AsyncClient(timeout=timeout) as cli:
            for attempt in range(retries + 1):
                try:
                    r = await cli.post(url, json=json, headers=headers)
                    r.raise_for_status()
                    return r.json()
                except Exception as e:
                    last_err = e
                    await asyncio.sleep(backoff * (2 ** attempt))
        raise HTTPException(502, f"downstream_error:{type(last_err).__name__}:{last_err}")

# ── DB persistence for chat ---------------------------------------------------
try:
    from db import get_session
    from repo import upsert_conversation, insert_message
except Exception:
    from db import get_session  # type: ignore
    from repo import upsert_conversation, insert_message  # type: ignore

# Wrap possible async-generator get_session into a true async context manager
@asynccontextmanager
async def _open_session():
    cm = get_session()
    # real async context manager?
    if hasattr(cm, "__aenter__"):
        async with cm as s:
            yield s
        return
    # async generator fallback
    s = None
    try:
        s = await cm.__anext__()  # type: ignore[attr-defined]
        yield s
    finally:
        try:
            await cm.aclose()  # type: ignore[attr-defined]
        except Exception:
            pass

# ── App config & lifespan -----------------------------------------------------
SERVICE_TOKEN = os.getenv("SERVICE_TOKEN", "internal-token")
PLANNER_URL = os.getenv("PLANNER_URL", "http://travel-planner-service:8000")

planner_client = ServiceClient(PLANNER_URL, default_headers={"X-Service-Auth": SERVICE_TOKEN})

SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "3600"))
session_states: Dict[str, Dict[str, Any]] = {}
_seen_at: Dict[str, float] = {}

def _touch(uid: str) -> None:
    _seen_at[uid] = asyncio.get_event_loop().time()

def _gc_sessions() -> None:
    now = asyncio.get_event_loop().time()
    expired = [uid for uid, ts in _seen_at.items() if now - ts > SESSION_TTL_SECONDS]
    for uid in expired:
        session_states.pop(uid, None); _seen_at.pop(uid, None)

def _ensure_user_session(user_id: str) -> None:
    if user_id not in session_states:
        session_states[user_id] = {
            "current_thread_id": None,
            "conversation_thread_history": [],
            "user_config": {},
            "parsed": {},
        }

def _user_from_auth(authorization: Optional[str]) -> str:
    return "demo_user" if not authorization else "user_001"

def _merge_structured_fields(target: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(target)
    for k in ("origin","destination","depart_date","return_date","pax","budget","prefs"):
        v = (override or {}).get(k)
        if v not in (None, "", {}):
            out[k] = v
    return out

@asynccontextmanager
async def lifespan(app: FastAPI):
    if GenAIAsyncClient and GENAI_API_KEY:
        app.state.genai = GenAIAsyncClient(api_key=GENAI_API_KEY)
    else:
        app.state.genai = None
    try:
        yield
    finally:
        genai = getattr(app.state, "genai", None)
        if genai is not None and hasattr(genai, "close"):
            try:
                await genai.close()
            except Exception:
                pass

app = FastAPI(title="chat-service", version="3.0.0", docs_url="/docs")

# ── Healthcheck ---------------------------------------------------------------
@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}

# ── Public chat endpoint ------------------------------------------------------
@app.post("/message", response_model=ChatResponse)
async def message(
    payload: ChatInput,
    authorization: Optional[str] = Header(default=None),
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    request: Request = None,
):
    user_id = _user_from_auth(authorization)
    _gc_sessions(); _touch(user_id); _ensure_user_session(user_id)

    try:
        connect_database()
    except Exception:
        pass

    thread_id = payload.thread_id or session_states[user_id]["current_thread_id"] or str(uuid.uuid4())

    if session_states[user_id]["current_thread_id"] and thread_id != session_states[user_id]["current_thread_id"]:
        try:
            save_conversation_thread_to_db(
                user_id=user_id,
                thread_id=session_states[user_id]["current_thread_id"],
                conversation_history=session_states[user_id]["conversation_thread_history"],
                user_config=session_states[user_id]["user_config"],
            )
        except Exception:
            pass

    session_states[user_id]["current_thread_id"] = thread_id
    session_states[user_id]["conversation_thread_history"].append({"role":"user","message":payload.message})

    # Persist "user" message
    try:
        async with _open_session() as s:
            await upsert_conversation(s, thread_id, user_id)
            await insert_message(s, thread_id, "user", payload.message, {})
            await s.commit()
    except Exception as e:
        print("chat db error (user msg):", e)

    async def _planner_call(planner_payload: Dict[str, Any]) -> Dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        return await planner_client.post_json("/plan_experience", planner_payload, extra_headers=headers)

    updated_state = call_get_updated_state(
        user_id=user_id,
        current_thread_id=thread_id,
        user_config=session_states[user_id]["user_config"],
        history=session_states[user_id]["conversation_thread_history"],
    )

    agent_result: Dict[str, Any] = await invoke_agent(
        user_id=user_id,
        message=payload.message,
        state=updated_state,
        planner_call=_planner_call,
    )

    if "parsed" in agent_result:
        session_states[user_id]["parsed"] = _merge_structured_fields(
            session_states[user_id]["parsed"], agent_result["parsed"]
        )

    if "planner_request" in agent_result and isinstance(agent_result["planner_request"], dict):
        plan = await _planner_call(agent_result["planner_request"])
        agent_result["plan"] = plan

    text = agent_result.get("text") or agent_result.get("reply") or "Okay."
    session_states[user_id]["conversation_thread_history"].append({"role":"assistant","message":text})

    # Persist "assistant" message
    try:
        async with _open_session() as s:
            await upsert_conversation(s, thread_id, user_id)
            await insert_message(s, thread_id, "assistant", text, {"plan": bool(agent_result.get("plan"))})
            await s.commit()
    except Exception as e:
        print("chat db error (assistant msg):", e)

    return ChatResponse(
        user_id=user_id,
        thread_id=thread_id,
        text=text,
        plan=agent_result.get("plan"),
        suggestions=agent_result.get("suggestions", []),
        meta=agent_result.get("meta", {}),
    )
