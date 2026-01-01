# chat-service/main.py
from __future__ import annotations

import asyncio
import datetime as _dt
import os
import uuid
import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional, List

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

# -----------------------------
# Logging Configuration
# -----------------------------
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# Create logger for this service
logger = logging.getLogger("chat-service")

# Set log levels for different components
logging.getLogger("httpx").setLevel(logging.WARNING)  # Reduce HTTP client noise
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("uvicorn.access").setLevel(logging.WARNING)  # Reduce access log noise

# -----------------------------
# Optional Google client hardening
# -----------------------------
try:
    import google.genai.client as _ggc  # type: ignore

    def _safe_client_del(self):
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

try:
    from google.genai._api_client import BaseApiClient  # type: ignore

    async def _safe_aclose(self):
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


# -----------------------------
# Schemas (lightweight)
# -----------------------------
class ChatInput(BaseModel):
    message: str
    thread_id: Optional[str] = None  # optional, we’ll generate if missing


# -----------------------------
# Orchestrator fallback
# -----------------------------
try:
    from multi_agents import invoke_agent as _base_invoke_agent
    
    async def _invoke_agent(user_id: str, message: str, state: Dict[str, Any], planner_call):
        """Wrapper to match the multi_agents.invoke_agent signature."""
        config_for_this_user = {
            "user_id": user_id,
            "thread_id": state.get("current_thread_id"),
            "experiences": None,  # Travel plan data (to be fetched from planner service)
            "itinerary": None,    # Itinerary data (to be fetched from planner service)
            **state.get("user_config", {})
        }
        
        # Call the real multi-agent system
        raw_llm_response, prompt_list = await _base_invoke_agent(message, config_for_this_user)
        
        # Return in the format main.py expects
        return {
            "text": raw_llm_response,
            "reply": raw_llm_response,
            "suggestions": prompt_list or [],
            "meta": {}
        }
        
except Exception as e:
    print(f"Failed to import multi_agents: {e}")
    async def _invoke_agent(user_id: str, message: str, state: Dict[str, Any], planner_call):
        """Very small stub if your multi-agent import fails."""
        today = _dt.date.today()
        depart = today + _dt.timedelta(days=7)
        ret = depart + _dt.timedelta(days=3)
        try:
            plan = await planner_call(
                {
                    "user_id": user_id,
                    "origin": state.get("origin"),
                    "destination": state.get("last_city") or "Anuradhapura",
                    "depart_date": depart.isoformat(),
                    "return_date": ret.isoformat(),
                    "pax": 1,
                    "budget": None,
                    "prefs": {},
                    "experience_queries": [],
                }
            )
        except Exception:
            plan = None
        return {"text": "Okay.", "plan": plan, "suggestions": ["Add Nuwara Eliya?", "Show a day-wise plan?"]}


# -----------------------------
# Utility funcs (safe fallbacks)
# -----------------------------
try:
    from utility_funcs import (
        call_get_updated_state,
        save_conversation_thread_to_db,
        fetch_conversation_thread_from_db,
        search_memory_fun,
        add_to_memory_fun,
    )
except Exception:
    async def call_get_updated_state(**kw):
        return kw

    def save_conversation_thread_to_db(**kw):
        pass

    def fetch_conversation_thread_from_db(user_id, thread_id):
        return None

    async def search_memory_fun(queries, user_id, thread_id, top_k=8):
        return {"results": []}

    async def add_to_memory_fun(model_response, user_response, user_id, thread_id, meta=None):
        return {"status": "skipped"}


# -----------------------------
# Downstream Service Client
# -----------------------------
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
    ):
        url = f"{self.base_url}{path}"
        headers = {**self.default_headers, **(extra_headers or {})}
        timeout = timeout or httpx.Timeout(8.0, connect=2.0)
        last_err: Optional[Exception] = None
        async with httpx.AsyncClient(timeout=timeout) as cli:
            for attempt in range(retries + 1):
                try:
                    r = await cli.post(url, json=json, headers=headers)
                    r.raise_for_status()
                    return r.json()
                except Exception as e:
                    last_err = e
                    await asyncio.sleep(backoff * (2 ** attempt))
        raise HTTPException(
            502, f"downstream_error:{type(last_err).__name__}:{last_err}"
        )


# -----------------------------
# DB layer
# -----------------------------
from db import get_session, ensure_schema  # from your db/session.py
from repo import upsert_conversation, insert_message

# -----------------------------
# Config
# -----------------------------
SERVICE_TOKEN = os.getenv("SERVICE_TOKEN", "internal")

PLANNER_URL = os.getenv("PLANNER_URL", "http://localhost:8005")
planner_client = ServiceClient(
    PLANNER_URL, default_headers={"X-Service-Auth": SERVICE_TOKEN}
)

SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "3600"))

ENABLE_MEMORY = (os.getenv("ENABLE_MEMORY", "true").lower() == "true")
MEMORY_TOP_K = int(os.getenv("MEMORY_TOP_K", "8"))

# Database persistence (disabled for now - using in-memory sessions only)
ENABLE_DB_PERSISTENCE = False  # Set to True to enable PostgreSQL persistence

# -----------------------------
# In-memory session state
# -----------------------------
session_states: Dict[str, Dict[str, Any]] = {}
_seen_at: Dict[str, float] = {}


def _touch(uid: str) -> None:
    _seen_at[uid] = asyncio.get_event_loop().time()


def _gc_sessions() -> None:
    now = asyncio.get_event_loop().time()
    expired = [uid for uid, ts in _seen_at.items() if now - ts > SESSION_TTL_SECONDS]
    for uid in expired:
        session_states.pop(uid, None)
        _seen_at.pop(uid, None)


def _ensure_user_session(user_id: str) -> None:
    if user_id not in session_states:
        from follow_up_generator import FollowUpGenerator
        session_states[user_id] = {
            "current_thread_id": None,
            "conversation_thread_history": [],
            "user_config": {},
            "parsed": {},
            "follow_up_generator": FollowUpGenerator(),  # Track trip planning context
        }


def _user_from_auth(authorization: Optional[str]) -> str:
    # swap to real auth mapping later
    return "demo_user" if not authorization else "user_001"


def _merge_structured_fields(
    target: Dict[str, Any], override: Dict[str, Any]
) -> Dict[str, Any]:
    out = dict(target)
    for k in ("origin", "destination", "depart_date", "return_date", "pax", "budget", "prefs"):
        v = (override or {}).get(k)
        if v not in (None, "", {}):
            out[k] = v
    return out


def _format_memory_context(memory_rows: List[Dict[str, Any]], max_chars: int = 2200) -> str:
    """
    Turn vector-search hits into a compact text block the agent can consume.
    Keeps it small to avoid token bloat.
    """
    if not memory_rows:
        return ""

    lines: List[str] = []
    for r in memory_rows:
        role = (r.get("role") or "unknown").strip()
        txt = (r.get("text") or "").strip()
        score = r.get("score")
        if not txt:
            continue
        # keep each hit short
        if len(txt) > 280:
            txt = txt[:280] + "…"
        if isinstance(score, (int, float)):
            lines.append(f"- [{role}] (score={score:.3f}) {txt}")
        else:
            lines.append(f"- [{role}] {txt}")

    block = "Relevant memory (semantic search):\n" + "\n".join(lines)
    if len(block) > max_chars:
        block = block[:max_chars] + "…"
    return block


async def _extract_trip_entities(message: str) -> Dict[str, Any]:
    """
    Extract trip planning entities from user message using LLM.
    Returns structured data for follow-up generator.
    """
    try:
        from multi_agents import model_chat
    except:
        # If model_chat is not available, skip extraction
        return {}
    
    from datetime import date
    import json
    
    extraction_prompt = f"""Extract trip planning information from this message. Return ONLY valid JSON.

Message: "{message}"

Extract any of these fields if mentioned (use null for missing):
{{
  "destination": "city/country name",
  "origin": "departure city",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "budget": number,
  "budget_currency": "USD/EUR/etc",
  "num_travelers": number,
  "accommodation_type": "hotel/hostel/airbnb",
  "interests": ["culture", "food", "adventure"],
  "dietary_restrictions": ["vegetarian", "vegan", "gluten-free"],
  "activity_pace": "relaxed/moderate/packed"
}}

Return ONLY the JSON object, no explanation."""

    try:
        response = await model_chat.ainvoke(extraction_prompt)
        content = response.content if hasattr(response, 'content') else str(response)
        
        # Extract JSON from markdown code blocks
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()
        
        entities = json.loads(content)
        
        # Convert date strings to date objects
        if entities.get('start_date'):
            try:
                entities['start_date'] = date.fromisoformat(entities['start_date'])
            except:
                entities['start_date'] = None
        
        if entities.get('end_date'):
            try:
                entities['end_date'] = date.fromisoformat(entities['end_date'])
            except:
                entities['end_date'] = None
        
        return entities
    except Exception as e:
        # Return empty dict if extraction fails
        return {}


# -----------------------------
# FastAPI app (with lifespan)
# -----------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=" * 60)
    logger.info("🚀 Chat Service Starting Up")
    logger.info("=" * 60)
    
    # Database schema initialization disabled (using in-memory sessions)
    if ENABLE_DB_PERSISTENCE:
        logger.info("📊 Database persistence: ENABLED")
        try:
            await ensure_schema()
            logger.info("✅ Database schema initialized")
        except Exception as e:
            logger.error(f"❌ Database schema initialization failed: {e}")
    else:
        logger.info("📊 Database persistence: DISABLED (using in-memory sessions)")
    
    logger.info(f"💾 Memory service: {'ENABLED' if ENABLE_MEMORY else 'DISABLED'}")
    logger.info(f"⏱️  Session TTL: {SESSION_TTL_SECONDS} seconds")
    logger.info(f"🔗 Planner service: {PLANNER_URL}")
    logger.info("=" * 60)
    logger.info("✅ Chat Service Ready")
    logger.info("=" * 60)
    
    yield
    
    logger.info("🛑 Chat Service Shutting Down")


app = FastAPI(title="chat-service", version="3.1.0", docs_url="/docs", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/message")
async def message(
    payload: ChatInput,
    authorization: Optional[str] = Header(default=None),
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    request: Request = None,
):
    user_id = _user_from_auth(authorization)
    
    logger.info("=" * 60)
    logger.info(f"📨 New Message Request")
    logger.info(f"👤 User: {user_id}")
    logger.info(f"💬 Message: {payload.message[:100]}{'...' if len(payload.message) > 100 else ''}")
    logger.info(f"🔖 Thread ID: {payload.thread_id or 'new'}")
    
    _gc_sessions()
    _touch(user_id)
    _ensure_user_session(user_id)

    # ---- Thread handling: generate if missing
    incoming_thread_id = (payload.thread_id or "").strip()
    current_thread = session_states[user_id]["current_thread_id"]
    thread_id = incoming_thread_id or current_thread or str(uuid.uuid4())
    
    if not incoming_thread_id and not current_thread:
        logger.info(f"🆕 Generated new thread ID: {thread_id}")

    # If switching threads, flush previous in-memory history to your persistence hook (optional)
    if current_thread and thread_id != current_thread:
        logger.info(f"🔄 Switching threads: {current_thread} → {thread_id}")
        try:
            save_conversation_thread_to_db(
                user_id=user_id,
                thread_id=current_thread,
                conversation_history=session_states[user_id]["conversation_thread_history"],
                user_config=session_states[user_id]["user_config"],
            )
        except Exception:
            pass

    # Bind new current thread and log user message in memory
    session_states[user_id]["current_thread_id"] = thread_id
    session_states[user_id]["conversation_thread_history"].append(
        {"role": "user", "message": payload.message}
    )
    
    logger.info(f"📝 Message added to in-memory history (total: {len(session_states[user_id]['conversation_thread_history'])} messages)")

    # ---- Persist USER message to DB (disabled - using in-memory only)
    if ENABLE_DB_PERSISTENCE:
        logger.debug("💾 Persisting user message to database")
        try:
            async with get_session() as s:
                await upsert_conversation(s, thread_id, user_id)
                await insert_message(
                    s,
                    thread_id,
                    "user",
                    payload.message,
                    {"idempotency_key": idempotency_key or "", "source": "api"},
                )
                await s.commit()
                logger.debug("✅ User message persisted to database")
        except Exception as e:
            logger.error(f"❌ Database error (user msg): {e}")

    # ---- Pull semantic memory BEFORE invoking agent
    memory_results: List[Dict[str, Any]] = []
    memory_context_text: str = ""
    if ENABLE_MEMORY:
        logger.info("🧠 Searching semantic memory...")
        try:
            mem = await search_memory_fun([payload.message], user_id, thread_id, top_k=MEMORY_TOP_K)
            memory_results = (mem or {}).get("results", []) or []
            memory_context_text = _format_memory_context(memory_results)
            logger.info(f"✅ Found {len(memory_results)} relevant memories")
        except Exception as e:
            logger.warning(f"⚠️  Memory search failed: {e}")
            memory_results = []
            memory_context_text = ""
            memory_results = []
            memory_context_text = ""

    # ---- Extract trip entities and update follow-up generator context
    generator = session_states[user_id].get("follow_up_generator")
    if generator:
        logger.info("🎯 Extracting trip entities...")
        try:
            entities = await _extract_trip_entities(payload.message)
            if entities:  # Only update if extraction succeeded
                generator.update_context_from_message(payload.message, entities)
                logger.info(f"✅ Extracted entities: {list(entities.keys())}")
            else:
                logger.debug("ℹ️  No entities extracted")
        except Exception as e:
            logger.warning(f"⚠️  Entity extraction failed: {e}")

    # ---- Define planner call wrapper
    async def _planner_call(planner_payload: Dict[str, Any]) -> Dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        return await planner_client.post_json(
            "/plan_experience", planner_payload, extra_headers=headers
        )

    # ---- Build updated state for agent
    logger.info("🤖 Invoking multi-agent system...")
    updated_state = {
        "user_id": user_id,
        "current_thread_id": thread_id,
        "user_config": session_states[user_id]["user_config"],
        "history": session_states[user_id]["conversation_thread_history"],
        # memory payload (structured + compact text)
        "memory_context": memory_results,
        "memory_context_text": memory_context_text,
    }

    # ---- Invoke agent
    agent_result: Dict[str, Any] = await _invoke_agent(
        user_id=user_id, message=payload.message, state=updated_state, planner_call=_planner_call
    )
    logger.info(f"✅ Agent response received")
    logger.debug(f"Agent result keys: {list(agent_result.keys())}")

    # Merge parsed structured fields (if present)
    if "parsed" in agent_result:
        session_states[user_id]["parsed"] = _merge_structured_fields(
            session_states[user_id]["parsed"], agent_result["parsed"]
        )
        logger.debug(f"📋 Merged parsed fields: {list(agent_result['parsed'].keys())}")

    # If agent returned a planner request, call planner and attach
    if "planner_request" in agent_result and isinstance(agent_result["planner_request"], dict):
        logger.info(f"📞 Agent requested planner call")
        try:
            plan = await _planner_call(agent_result["planner_request"])
            agent_result["plan"] = plan
            logger.info(f"✅ Planner call successful")
        except Exception as e:
            logger.warning(f"⚠️  Planner call failed: {e}")
            pass

    # Compose assistant text
    text = agent_result.get("text") or agent_result.get("reply") or "Okay."
    session_states[user_id]["conversation_thread_history"].append(
        {"role": "assistant", "message": text}
    )
    logger.info(f"💬 Assistant response: {text[:100]}{'...' if len(text) > 100 else ''}")

    # ---- Persist ASSISTANT message to DB (disabled - using in-memory only)
    if ENABLE_DB_PERSISTENCE:
        try:
            logger.debug(f"💾 Persisting assistant message to database...")
            async with get_session() as s:
                await upsert_conversation(s, thread_id, user_id)
                await insert_message(
                    s,
                    thread_id,
                    "assistant",
                    text,
                    {
                        "plan": bool(agent_result.get("plan")),
                        "idempotency_key": idempotency_key or "",
                        "source": "api",
                    },
                )
                await s.commit()
            logger.debug(f"✅ Assistant message persisted")
        except Exception as e:
            logger.error(f"❌ Database error (assistant msg): {e}")

    # ---- Store this turn into Memory DB (async best-effort)
    if ENABLE_MEMORY:
        try:
            logger.info(f"💾 Storing conversation turn to memory service...")
            await add_to_memory_fun(
                model_response=text,
                user_response=payload.message,
                user_id=user_id,
                thread_id=thread_id,
                meta={"source": "chat-service", "idempotency_key": idempotency_key or ""},
            )
            logger.info(f"✅ Memory stored successfully")
        except Exception as e:
            logger.warning(f"⚠️  Memory storage failed: {e}")
            pass

    # Shape response (plain dict)
    _meta = agent_result.get("meta", {}) or {}
    _suggestions = agent_result.get("suggestions", []) or []
    _objs = _meta.get("travel_data_objects") or []
    logger.debug(f"📦 Response metadata: suggestions={len(_suggestions)}, data_objects={len(_objs)}")

    # ---- Generate follow-up questions if trip planning
    follow_up_questions = []
    trip_context = None
    completion_percentage = 0
    ready_for_planning = False
    
    if generator:
        # Check if this is a trip planning conversation
        message_lower = payload.message.lower()
        is_trip_planning = any(kw in message_lower for kw in 
            ['trip', 'travel', 'plan', 'visit', 'vacation', 'holiday', 
             'itinerary', 'destination', 'book', 'fly', 'tour'])
        
        if is_trip_planning:
            logger.info(f"🗺️  Detected trip planning conversation")
            completion_percentage = generator.get_completion_percentage()
            ready_for_planning = generator.is_ready_for_planning()
            logger.info(f"📊 Trip completion: {completion_percentage:.1f}% (ready: {ready_for_planning})")
            
            # Generate follow-up questions if not ready
            if not ready_for_planning:
                logger.info(f"❓ Generating follow-up questions (not ready for planning)...")
                follow_up_questions = generator.generate_follow_up_questions(max_questions=2)
                logger.info(f"✅ Generated {len(follow_up_questions)} follow-up questions")
            elif completion_percentage < 70:
                # Have required but missing recommended
                logger.info(f"❓ Generating follow-up questions (below 70% completion)...")
                follow_up_questions = generator.generate_follow_up_questions(max_questions=1)
                logger.info(f"✅ Generated {len(follow_up_questions)} follow-up question")
            
            # Generate confirmation summary if we have some info
            if completion_percentage > 20:
                logger.debug(f"📝 Generating trip context summary...")
                trip_context = generator.generate_confirmation_summary()
                logger.debug(f"✅ Trip context generated")

    logger.info("=" * 60)
    logger.info(f"✅ Request completed successfully")
    logger.info(f"📤 Response: {len(text)} chars, {len(follow_up_questions)} follow-ups, {len(_suggestions)} suggestions")
    logger.info("=" * 60)
    
    return {
        "response": text,
        "prompt_suggestion": (_suggestions[0] if _suggestions else ""),
        "travel_data_objects": _objs,
        # ---- NEW: Follow-up questions and trip context
        "follow_up_questions": follow_up_questions,
        "trip_context": trip_context,
        "trip_context_complete": ready_for_planning,
        "completion_percentage": completion_percentage,
        # ----
        "meta": {
            **_meta,
            # optional: expose whether memory was used (helpful for debugging)
            "memory_used": bool(memory_results),
            "memory_hits": len(memory_results),
        },
        # back-compat
        "user_id": user_id,
        "thread_id": thread_id,
        "text": text,
        "plan": agent_result.get("plan"),
        "suggestions": _suggestions,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
